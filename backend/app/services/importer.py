"""Plan a single-world import without mutating ORM records.

The same key mapping is used for previews, commits, and author-reviewed AI output.
Object IDs are namespaced by source and destination, so copying a world cannot
replace another world's records. Natural keys are a fallback for independent files.
"""

from __future__ import annotations

import unicodedata
from collections import defaultdict
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import HTTPException

from app.schemas.transfer import ImportRequest
from app.services.archive import KINDS, Plan, Row, Snapshot, digest
from app.services.chronology import order_for
from app.services.records import content_hash

LABELS = {"documents": "来源", "entities": "设定", "relations": "关系", "events": "事件", "issues": "检查结果"}


def identity(kind: str, row: Row):
    def norm(text: str):
        return unicodedata.normalize("NFKC", text).strip().casefold()

    if kind == "documents":
        return ("url", row["url"]) if row.get("url") else ("content", norm(row["title"]), content_hash(row["content"]))
    if kind == "entities":
        return row["entity_type"], norm(row["name"])
    if kind == "events":
        review = row.get("meta", {}).get("time_review")
        label = review.get("original_date") if isinstance(review, dict) else None
        return norm(row["title"]), label or row["date"], row.get("source_document_id")
    if kind == "relations":
        return row["source_id"], row["target_id"], row["relation_type"], row.get("label") or "", row.get("date_start")
    return row["issue_type"], row.get("entity1_id"), row.get("entity2_id"), row["title"], digest(row.get("meta"))


def merged(old, new):
    """Non-destructive merge. Never overwrite authoritative scalar text."""
    if old is None or old == "":
        return new
    if isinstance(old, dict) and isinstance(new, dict):
        return {**old, **{key: merged(old.get(key), value) for key, value in new.items()}}
    if isinstance(old, list) and isinstance(new, list):
        result = list(old)
        for item in new:
            if item not in result:
                result.append(item)
        return result
    return old


def combine(old: Row | None, incoming: Row, strategy: str) -> Row:
    if not old:
        return incoming
    if strategy == "skip":
        return old
    if strategy == "overwrite":
        return {**old, **incoming}
    result = merged(old, incoming)
    if "date_order" in old:
        # A review and its ordering belong to the same, previously approved date.
        if "time_review" in old["meta"]:
            result["meta"]["time_review"] = old["meta"]["time_review"]
        elif old["date"] != incoming["date"]:
            result["meta"].pop("time_review", None)
    # A body, its hash and its analysis must always describe the same source version.
    if "content" in old and old["content"] != incoming.get("content"):
        for name in ("content_hash", "analysis_summary", "status", "meta"):
            result[name] = old.get(name)
    return result


def local_id(source: str, target: str, kind: str, key: str) -> str:
    if source == target:
        try:
            return str(UUID(key))
        except ValueError:
            pass
    return str(uuid5(NAMESPACE_URL, digest(["nexus-lore", source, target, kind, key])))


class ReferenceMap:
    def __init__(self, source: str, target: str, before: Snapshot):
        self.source, self.target, self.before = source, target, before
        self.mapping: dict[str, dict[str, str]] = defaultdict(dict)
        self.used: dict[str, set[str]] = defaultdict(set)
        self.keys = defaultdict(lambda: defaultdict(list))
        for kind in LABELS:
            for key, row in before[kind].items():
                self.keys[kind][identity(kind, row)].append(key)

    def register(self, kind: str, row: Row):
        old_id = row["id"]
        if old_id in self.mapping[kind]:
            raise HTTPException(422, f"{LABELS[kind]}中存在重复 ID")
        destination = local_id(self.source, self.target, kind, old_id)
        if destination not in self.before[kind]:
            matches = self.keys[kind].get(identity(kind, row), [])
            if len(matches) > 1:
                raise HTTPException(409, f"目标世界有多条同名{LABELS[kind]}，请先核对重复记录")
            if matches:
                destination = matches[0]
        if destination in self.used[kind]:
            raise HTTPException(422, f"多个{LABELS[kind]}指向同一目标，请先核对文件")
        self.mapping[kind][old_id] = destination
        self.used[kind].add(destination)

    def ref(self, kind: str, key: str | None, *, optional: bool = False):
        if key is None:
            return None
        if not isinstance(key, str):
            raise HTTPException(422, f"{LABELS[kind]}引用必须是字符串")
        if key in self.mapping[kind]:
            return self.mapping[kind][key]
        if self.source == self.target and key in self.before[kind]:
            return key
        if optional:
            return None
        raise HTTPException(422, f"备份中存在失效或跨世界的{LABELS[kind]}引用")

    def metadata(self, value, parent=""):
        # Only rewrite documented reference fields. Don't replace UUID-like text inside prose.
        if isinstance(value, list):
            return [self.metadata(item, parent) for item in value]
        if not isinstance(value, dict):
            return value
        dest = {}
        for field, item in value.items():
            if field == "mapped_entity_ids" and isinstance(item, list):
                dest[field] = [local for key in item if (local := self.ref("entities", key, optional=True))]
                continue
            group = {
                "document_id": "documents",
                "source_document_id": "documents",
                "relation_id": "relations",
                "event_id": "events",
                "death_event_id": "events",
                "later_event_id": "events",
                "anchor_id": "events",
                "entity_id": "entities",
            }.get(field)
            if field == "id" and parent == "co_entities":
                group = "entities"
            dest[field] = self.ref(group, item, optional=True) if group else self.metadata(item, field)
        return dest

    def links(self, kind: str, row: Row) -> Row:
        if "source_document_id" in row:
            row["source_document_id"] = self.ref("documents", row["source_document_id"])
        if kind == "relations":
            for key in ("source_id", "target_id"):
                row[key] = self.ref("entities", row[key])
            if row["source_id"] == row["target_id"]:
                raise HTTPException(422, "关系不能指向自身")
        if kind == "entities":
            row["faction_id"] = self.ref("entities", row["faction_id"])
        if kind == "events":
            row["entity_ids"] = list(dict.fromkeys(self.ref("entities", key) for key in row["entity_ids"]))
            row["date_order"] = row["date_order"] or order_for(row["date"])
        if kind == "issues":
            for key in ("entity1_id", "entity2_id", "source_lore_id"):
                row[key] = self.ref("entities", row[key])
            row["meta"] = self.metadata(row["meta"])
        if kind == "documents":
            row["content_hash"] = content_hash(row["content"])
        return row


def prepare_import(
    request: ImportRequest, before: Snapshot, *, ai_document: str | None = None
) -> tuple[Plan, ReferenceMap]:
    files = request.archive
    target = request.world_id
    sources = {world.id: world for world in files.worlds}
    if len(sources) != len(files.worlds):
        raise HTTPException(422, "备份中有重复的世界 ID")
    source = request.source_world_id or (files.worlds[0].id if len(files.worlds) == 1 else None)
    if source not in sources:
        raise HTTPException(422, "请从备份中选择一个世界")
    world = sources[source]
    plan = Plan(before, world.name, request.strategy)
    refs = ReferenceMap(source, target, before)
    staged = {kind: [] for kind in LABELS}
    for kind in LABELS:
        for entry in getattr(files, kind):
            if entry.world_id not in sources:
                raise HTTPException(422, f"备份中的{LABELS[kind]}缺少所属世界")
            if entry.world_id == source:
                staged[kind].append(entry.model_dump(mode="json"))

    # Register independent IDs first. Relations and events use the resolved IDs in their natural keys.
    for kind in ("documents", "entities"):
        for row in staged[kind]:
            refs.register(kind, row)
    for kind in LABELS:
        for row in staged[kind]:
            refs.links(kind, row)
            if kind not in ("documents", "entities"):
                refs.register(kind, row)

    if request.include_world:
        settings = world.model_dump(exclude={"id", "slug", "created_at", "updated_at"})
        settings["meta"] = refs.metadata(settings["meta"])
        plan.add("worlds", combine(before["worlds"][target], settings, request.strategy))

    for kind in KINDS[1:]:
        for incoming in staged[kind]:
            key = refs.ref(kind, incoming["id"])
            if kind != "issues":
                incoming["meta"] = refs.metadata(incoming["meta"])
            incoming.update(id=key, world_id=target)
            old = before[kind].get(key)
            if old:
                for timestamp in ("created_at", "updated_at"):
                    incoming.pop(timestamp, None)
            if kind == "documents" and old and incoming["content"] != old["content"]:
                plan.warnings.append(f"《{incoming['title']}》正文与目标来源不同")
            row = combine(old, incoming, request.strategy)
            if kind == "documents" and key == ai_document:
                row = {**row, "status": "analyzed", "analysis_summary": incoming["analysis_summary"]}
            plan.add(kind, row)
    entities = {**before["entities"], **plan.writes["entities"]}
    for entity in entities.values():
        faction = entity["faction_id"]
        if faction and (faction == entity["id"] or entities.get(faction, {}).get("entity_type") != "faction"):
            raise HTTPException(422, f"《{entity['name']}》的所属势力无效")
    urls = [item["url"] for item in {**before["documents"], **plan.writes["documents"]}.values() if item["url"]]
    if len(set(urls)) != len(urls):
        raise HTTPException(422, "同一世界的来源 URL 必须唯一")
    return plan, refs
