"""Shared source normalization, portable list filters and reference maintenance."""

import hashlib
from urllib.parse import urlsplit

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entity, Event, LintIssue, Relation, SourceDocument


def content_hash(content: str) -> str:
    normalized = "\n".join(line.rstrip() for line in content.strip().splitlines())
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def public_url(value: str | None) -> str | None:
    if not value or not value.strip():
        return None
    url = value.strip()
    try:
        parsed = urlsplit(url)
        if parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username and not parsed.password:
            return url
    except ValueError:
        pass
    return None


def document_ids(primary: str | None, meta: dict) -> set[str]:
    """Sources referenced by an entity, including subsequent stories and excerpts."""
    result = {primary} if primary else set()
    profile = meta.get("profile")
    for entries in (meta.get("stories"), profile.get("evidence") if isinstance(profile, dict) else None):
        if isinstance(entries, list):
            result.update(
                item["document_id"]
                for item in entries
                if isinstance(item, dict) and isinstance(item.get("document_id"), str)
            )
    return result


def contains_value(db: AsyncSession, column, value: str):
    if db.get_bind().dialect.name == "postgresql":
        from sqlalchemy import String, any_, literal

        return literal(value, String()) == any_(column)
    values = func.json_each(column).table_valued("value")
    return select(1).select_from(values).where(values.c.value == value).exists()


async def remove_entity(db: AsyncSession, entity: Entity):
    # Array and JSON references aren't covered by ON DELETE. Retain the event and its evidence.
    key = entity.id
    for event in await db.scalars(
        select(Event).where(Event.world_id == entity.world_id, contains_value(db, Event.entity_ids, key))
    ):
        event.entity_ids = [item for item in event.entity_ids if item != key]
    await db.execute(
        update(Entity).where(Entity.world_id == entity.world_id, Entity.faction_id == key).values(faction_id=None)
    )
    await db.execute(
        delete(LintIssue).where(
            LintIssue.world_id == entity.world_id,
            or_(LintIssue.entity1_id == key, LintIssue.entity2_id == key, LintIssue.source_lore_id == key),
        )
    )
    await db.execute(
        delete(Relation).where(
            Relation.world_id == entity.world_id, or_(Relation.source_id == key, Relation.target_id == key)
        )
    )
    await db.delete(entity)
    await db.flush()


async def remove_document(db: AsyncSession, document: SourceDocument):
    for model in (Entity, Event, Relation):
        await db.execute(
            update(model)
            .where(model.world_id == document.world_id, model.source_document_id == document.id)
            .values(source_document_id=None)
        )
    await db.delete(document)
    await db.flush()
