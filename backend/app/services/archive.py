"""World snapshots and transactional change journals for imports and AI commits.

Round trips include all stored record fields but never provider configuration or
undo history. A journal stores only the records needed to reverse a change.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import delete, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entity, Event, ImportBatch, LintIssue, Relation, SourceDocument, World
from app.services.world_service import require_world

TABLES = {
    "worlds": World.__table__,
    "documents": SourceDocument.__table__,
    "entities": Entity.__table__,
    "relations": Relation.__table__,
    "events": Event.__table__,
    "issues": LintIssue.__table__,
}
KINDS = tuple(TABLES)
Row = dict[str, Any]
Snapshot = dict[str, dict[str, Row]]


def digest(data: Any) -> str:
    encoded = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode()).hexdigest()


def serializable(row) -> Row:
    return {key: val.isoformat() if isinstance(val, datetime) else val for key, val in row.items()}


async def snapshot(db: AsyncSession, world_id: str | None = None) -> Snapshot:
    result = {}
    for key, table in TABLES.items():
        stmt = select(table).order_by(table.c.id)
        if world_id:
            stmt = stmt.where((table.c.id if key == "worlds" else table.c.world_id) == world_id)
        rows = (await db.execute(stmt)).mappings()
        result[key] = {row["id"]: serializable(row) for row in rows}
    return result


async def export_archive(db: AsyncSession, world_id: str | None):
    if world_id is not None:
        await require_world(db, world_id)
    records = await snapshot(db, world_id)
    return {"schema_version": 2, **{key: list(items.values()) for key, items in records.items()}}


def empty_changes() -> Snapshot:
    return {key: {} for key in TABLES}


@dataclass
class Plan:
    before: Snapshot
    source_name: str
    strategy: str
    writes: Snapshot = field(default_factory=empty_changes)
    counts: dict = field(default_factory=lambda: {key: {"created": 0, "updated": 0, "skipped": 0} for key in KINDS})
    examples: list = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def add(self, key: str, row: Row):
        old = self.before[key].get(row["id"])
        if row["id"] in self.writes[key]:
            raise HTTPException(422, "备份中存在多条指向同一条目的记录，请先消除歧义")
        changed = [name for name, value in row.items() if not old or value != old.get(name)]
        action = "created" if not old else "updated" if changed else "skipped"
        if changed:
            # Omit the previous modification timestamp so SQLAlchemy applies onupdate.
            self.writes[key][row["id"]] = {k: v for k, v in row.items() if not old or k != "updated_at"}
        self.counts[key][action] += 1
        if len(self.examples) < 30:
            self.examples.append(
                {
                    "kind": key,
                    "action": action,
                    "title": row.get("name") or row.get("title") or row.get("label") or row.get("relation_type"),
                    "fields": changed if old else [],
                }
            )

    def preview(self, request_digest: str) -> dict:
        return {
            "source_name": self.source_name,
            "strategy": self.strategy,
            "counts": self.counts,
            "examples": self.examples,
            "warnings": self.warnings,
            "token": digest([digest(self.before), request_digest]),
        }

    def journal(self) -> dict:
        return {
            key: {row_id: self.before[key].get(row_id) for row_id in entries}
            for key, entries in self.writes.items()
            if entries
        }


def _values(row: Row) -> Row:
    result = dict(row)
    for column in ("created_at", "updated_at"):
        if column not in row:
            continue
        value = datetime.fromisoformat(row[column]) if row[column] else datetime.now(UTC)
        # SQLite CURRENT_TIMESTAMP is a naive UTC timestamp. asyncpg expects a zoned one.
        result[column] = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return result


async def _replace(db: AsyncSession, key: str, row: Row):
    table = TABLES[key]
    values = _values(row)
    record_id = values.pop("id")
    statement = update(table).where(table.c.id == record_id)
    if key != "worlds":
        statement = statement.where(table.c.world_id == values["world_id"])
    await db.execute(statement.values(**values))


async def _release_urls(db: AsyncSession, world_id: str, ids: list[str]):
    # URL uniqueness is checked on each statement. Release the affected values
    # in this transaction first so two sources can exchange URLs in either order.
    table = TABLES["documents"]
    for offset in range(0, len(ids), 500):
        await db.execute(
            update(table)
            .where(table.c.world_id == world_id, table.c.id.in_(ids[offset : offset + 500]))
            .values(url=None)
        )


async def apply_plan(db: AsyncSession, world_id: str, plan: Plan) -> ImportBatch | None:
    """The caller holds the destination world lock for the entire plan and write."""
    changes = plan.journal()
    if not changes:
        return None
    await _release_urls(
        db,
        world_id,
        [
            record_id
            for record_id, row in plan.writes["documents"].items()
            if (old := plan.before["documents"].get(record_id)) and old["url"] and old["url"] != row["url"]
        ],
    )
    for key, rows in plan.writes.items():
        if not rows:
            continue
        fresh = [row for record_id, row in rows.items() if record_id not in plan.before[key]]
        if fresh:
            # Entity faction IDs can refer to records later in the same file.
            inserts = [dict(row, faction_id=None) if key == "entities" else row for row in fresh]
            for offset in range(0, len(inserts), 250):
                await db.execute(insert(TABLES[key]), [_values(row) for row in inserts[offset : offset + 250]])
        for record_id, row in rows.items():
            if record_id in plan.before[key] or (key == "entities" and row.get("faction_id")):
                await _replace(db, key, row)
    batch = ImportBatch(
        created_at=datetime.now(UTC),
        world_id=world_id,
        source_name=plan.source_name,
        strategy=plan.strategy,
        counts=plan.counts,
        changes=changes,
        after_digest=digest(await snapshot(db, world_id)),
    )
    db.add(batch)
    await db.flush()
    return batch


async def rollback(db: AsyncSession, world_id: str, batch_id: str):
    await require_world(db, world_id, write=True)
    batch = await db.get(ImportBatch, batch_id, populate_existing=True)
    if not batch or batch.world_id != world_id:
        raise HTTPException(404, "当前世界中没有该导入记录")
    if batch.rolled_back:
        raise HTTPException(409, "此批次已经撤销")
    if digest(await snapshot(db, world_id)) != batch.after_digest:
        raise HTTPException(409, "导入后世界数据已变化。为保留后续编辑，未执行回滚。请先撤销较新的批次或核对备份。")
    await _release_urls(db, world_id, list(batch.changes.get("documents", {})))
    # Restore all existing references before removing newly inserted rows.
    for key in KINDS:
        for previous in batch.changes.get(key, {}).values():
            if previous is not None:
                await _replace(db, key, previous)
    for key in reversed(KINDS):
        inserted = [key_id for key_id, value in batch.changes.get(key, {}).items() if value is None]
        if not inserted:
            continue
        table = TABLES[key]
        # Avoid parameter limits on older SQLite builds and very large PostgreSQL archives.
        parts = [inserted[pos : pos + 500] for pos in range(0, len(inserted), 500)]
        if key == "entities":
            for part in parts:
                await db.execute(
                    update(table).where(table.c.world_id == world_id, table.c.id.in_(part)).values(faction_id=None)
                )
        for part in parts:
            await db.execute(delete(table).where(table.c.world_id == world_id, table.c.id.in_(part)))
    batch.rolled_back = True
    batch.changes = {}
    await db.flush()
