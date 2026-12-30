"""Convert model output to reviewable facts, then commit through the archive planner."""

from __future__ import annotations

import re
from collections.abc import AsyncIterator
from typing import get_args
from uuid import uuid4

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import SourceDocument
from app.schemas import (
    AiCommit,
    AiExtractEntity,
    AiExtractEvent,
    AiExtractResponse,
    CharacterField,
    ExtractType,
    RelationType,
)
from app.schemas.transfer import Archive, ImportRequest
from app.services.ai_service import ProviderError, ai_service, parse_result
from app.services.archive import apply_plan, snapshot
from app.services.importer import prepare_import
from app.services.records import content_hash
from app.services.world_service import require_world, resolve_world_id, scoped_record

ENTITY_TYPES = get_args(ExtractType)
RELATION_TYPES = get_args(RelationType)


def chunks(text: str, limit: int = 5000) -> list[str]:
    parts = []
    while len(text) > limit:
        boundaries = list(re.finditer(r"[\n。！？.!?]", text[limit // 2 : limit]))
        end = limit // 2 + boundaries[-1].end() if boundaries else limit
        parts.append(text[:end])
        text = text[end:]
    return [part for part in [*parts, text] if part.strip()]


def _string(value) -> str | None:
    if isinstance(value, (str, int, float)) and str(value).strip():
        return str(value).strip()
    return None


def _strings(raw) -> list[str]:
    if not isinstance(raw, list):
        return []
    return list(dict.fromkeys(value for item in raw if (value := _string(item))))


def _relations(raw):
    relations = []
    for item in raw if isinstance(raw, list) else []:
        if isinstance(item, list) and len(item) in (2, 3):
            item = dict(zip(("target", "relation_type", "label"), item, strict=False))
        if not isinstance(item, dict) or not (target := _string(item.get("target"))):
            continue
        kind = item.get("relation_type")
        relations.append((target, kind if kind in RELATION_TYPES else "other", _string(item.get("label"))))
    return list(dict.fromkeys(relations))


def excerpt(source: str, value) -> str | None:
    """A model-generated paraphrase is never stored as a verbatim quotation."""
    if isinstance(value, str):
        text = value.strip()
        if text and len(text) <= 500 and text in source:
            return text
    return None


def traits(entry: dict) -> dict[str, str]:
    profile = entry.get("character")
    if entry.get("entity_type") != "character" or not isinstance(profile, dict):
        return {}
    fields = {}
    for key in get_args(CharacterField):
        raw = profile.get(key)
        value = "、".join(_strings(raw)) if isinstance(raw, list) else _string(raw)
        if value and value.lower() not in {"null", "none", "未提及", "未知"}:
            fields[key] = value
    return fields


def consolidate(result: AiExtractResponse):
    # Some models repeat an occurrence as an event card. Keep explicit relationships intact.
    names = {event.title for event in result.events}
    linked = {target for item in result.entities for target, _, _ in item.relations}
    linked.update(name for item in result.events for name in item.entities)
    result.entities = [
        item
        for item in result.entities
        if not (item.entity_type == "event" and item.name in names - linked and not item.relations)
    ]


def collect(result: AiExtractResponse, raw: dict, types: list[str], source: str) -> None:
    entities = {(item.entity_type, item.name): item for item in result.entities}
    events = {(item.title, item.date): item for item in result.events}
    try:
        for entry in raw.get("entities", []):
            kind = entry.get("entity_type")
            if kind not in ENTITY_TYPES or not (name := _string(entry.get("name"))):
                raise ProviderError("模型返回了缺少名称或类型的设定，请重试。")
            if kind not in types:
                continue
            item = AiExtractEntity(
                name=name,
                character=traits(entry),
                source_text=excerpt(source, entry.get("source_text")),
                entity_type=kind,
                summary=_string(entry.get("summary")),
                background=_string(entry.get("background")),
                date=_string(entry.get("date")),
                date_context=_string(entry.get("date_context")),
                faction=_string(entry.get("faction")),
                tags=_strings(entry.get("tags")),
                relations=_relations(entry.get("relations")),
            )
            previous = entities.get((kind, name))
            if previous:
                previous.character = {**item.character, **previous.character}
                previous.source_text = previous.source_text or item.source_text
                previous.summary = previous.summary or item.summary
                previous.background = previous.background or item.background
                previous.faction = previous.faction or item.faction
                previous.tags = list(dict.fromkeys(previous.tags + item.tags))
                previous.relations = list(dict.fromkeys(previous.relations + item.relations))
            else:
                entities[kind, name] = item
                result.entities.append(item)
        if "event" not in types:
            return
        for entry in raw.get("events", []):
            event = AiExtractEvent(
                title=_string(entry.get("title")),
                source_text=excerpt(source, entry.get("source_text")),
                date=_string(entry.get("date")) or "unknown",
                description=_string(entry.get("description")),
                date_context=_string(entry.get("date_context")),
                tags=_strings(entry.get("tags")),
                entities=_strings(entry.get("entities")),
            )
            key = event.title, event.date
            if previous_event := events.get(key):
                previous_event.source_text = previous_event.source_text or event.source_text
                previous_event.description = previous_event.description or event.description
                previous_event.date_context = previous_event.date_context or event.date_context
                previous_event.tags = list(dict.fromkeys(previous_event.tags + event.tags))
                previous_event.entities = list(dict.fromkeys(previous_event.entities + event.entities))
            else:
                events[key] = event
                result.events.append(event)
    except (ValidationError, AttributeError, TypeError) as exc:
        raise ProviderError("模型返回的设定或事件字段格式无效，请重试。") from exc


async def extract_steps(text: str, types: list[str]) -> AsyncIterator[tuple[str, dict]]:
    result = AiExtractResponse()
    parts = chunks(text)
    for i, part in enumerate(parts):
        yield "chunk", {"index": i + 1, "total": len(parts)}
        pieces = []
        async for piece in ai_service.stream_tokens(part, types):
            pieces.append(piece)
            yield "token", {"text": piece}
        collect(result, parse_result("".join(pieces)), types, part)
    consolidate(result)
    yield "preview", result.model_dump()


async def validate_source(db: AsyncSession, world_id: str, document_id: str | None, text: str):
    if not document_id:
        return
    source = await scoped_record(db, SourceDocument, document_id, world_id)
    if source.status == "missing" or source.content != text:
        raise HTTPException(409, "来源已变更或尚无正文，请刷新后重新提取")


async def commit_extraction(db: AsyncSession, data: AiCommit) -> AiExtractResponse:
    scope = data.world_id
    await require_world(db, scope, write=True)
    before = await snapshot(db, scope)
    draft = data.result
    draft.batch_id = None
    draft.warnings = []
    draft.entities = [entity for entity in draft.entities if entity.entity_type in data.types]
    if "event" not in data.types:
        draft.events = []
    for fact in [*draft.entities, *draft.events]:
        fact.source_text = excerpt(data.text, fact.source_text)
    if not (draft.entities or draft.events):
        raise HTTPException(422, "没有可保存的提取结果")
    doc_id = data.source_document_id
    if doc_id:
        stored = before["documents"].get(doc_id)
        if not stored or stored["content"] != data.text or stored["status"] == "missing":
            raise HTTPException(409, "来源已变更或不存在，请重新提取")
    else:
        matches = [
            item["id"]
            for item in before["documents"].values()
            if not item["url"] and item["content"] == data.text and item["status"] != "missing"
        ]
        if len(matches) > 1:
            raise HTTPException(409, "存在多篇相同草稿，请从来源页选择原文")
        doc_id = matches[0] if matches else str(uuid4())
        stored = before["documents"].get(doc_id)
    summary = f"提取设定 {len(draft.entities)} 项，事件 {len(draft.events)} 个。"
    document = stored or {
        "id": doc_id,
        "world_id": scope,
        "title": data.source_title or "未命名草稿",
        "content": data.text,
    }
    document = {**document, "analysis_summary": summary, "status": "analyzed"}
    base = {"world_id": scope, "source_document_id": doc_id}
    names: dict[str, list[tuple[str, str]]] = {}
    for saved in before["entities"].values():
        names.setdefault(saved["name"], []).append((saved["entity_type"], saved["id"]))

    def resolve(name: str, kind: str | None = None) -> str | None:
        candidates = [key for current, key in names.get(name, []) if not kind or current == kind]
        if len(candidates) == 1:
            return candidates[0]
        note = f"“{name}”有同名设定或未入选，未自动建立关联。"
        if note not in draft.warnings:
            draft.warnings.append(note)
        return None

    entities, relations, events = [], [], []
    for item in draft.entities:
        matches = [key for kind, key in names.get(item.name, []) if kind == item.entity_type]
        if len(matches) > 1:
            raise HTTPException(409, f"“{item.name}”有多个同类型条目，请先核对同名设定")
        if not matches:
            names.setdefault(item.name, []).append((item.entity_type, str(uuid4())))

    for item in draft.entities:
        key = resolve(item.name, item.entity_type)
        faction = resolve(item.faction, "faction") if item.faction else None
        entity = {
            **base,
            **item.model_dump(exclude={"relations", "faction", "character"}),
            "meta": {"character": item.character} if item.entity_type == "character" and item.character else {},
            "id": key,
            "extracted_by_ai": True,
            "faction_id": faction if faction != key else None,
        }
        primary = before["entities"].get(key, {}).get("source_document_id")
        if primary and primary != doc_id:
            story = {"document_id": doc_id, "title": document["title"], "url": document.get("url")}
            entity["meta"]["stories"] = [story]
            if item.source_text:
                entity["meta"]["profile"] = {"evidence": [{**story, "excerpt": item.source_text}]}
                entity["source_text"] = None
        entities.append(entity)
        for target_name, kind, label in item.relations:
            target = resolve(target_name)
            if not target or target == key:
                continue
            relations.append(
                {
                    **base,
                    "id": str(uuid4()),
                    "source_id": key,
                    "target_id": target,
                    "relation_type": kind,
                    "label": label,
                }
            )

    sequence = content_hash(data.text)
    for i, item in enumerate(draft.events):
        item.entity_ids = list(dict.fromkeys(key for name in item.entities if (key := resolve(name))))
        events.append(
            {
                **base,
                **item.model_dump(exclude={"entities"}),
                "id": str(uuid4()),
                "extracted_by_ai": True,
                "meta": {"source_order": i, "sequence": sequence},
            }
        )

    bundle = Archive(
        worlds=[before["worlds"][scope]], documents=[document], entities=entities, relations=relations, events=events
    )
    request = ImportRequest(world_id=scope, archive=bundle, strategy="merge")
    plan, refs = prepare_import(request, before, ai_document=doc_id)
    plan.source_name = document["title"]
    plan.strategy = "ai"
    batch = await apply_plan(db, scope, plan)
    draft.batch_id = batch.id if batch else None
    draft.source_document_id = doc_id
    for item in draft.events:
        item.entity_ids = [refs.ref("entities", key) for key in item.entity_ids]
    return draft


async def analyze_and_persist(
    db: AsyncSession,
    *,
    text: str,
    world_id: str | None,
    source_document_id: str | None = None,
    types: list[str] | None = None,
) -> AiExtractResponse:
    """Compatibility route. The interactive editor uses the preview/commit split."""
    scope = await resolve_world_id(db, world_id)
    await validate_source(db, scope, source_document_id, text)
    requested = types or list(ENTITY_TYPES)
    draft = AiExtractResponse()
    for part in chunks(text):
        collect(draft, await ai_service.extract_lore(part, requested), requested, part)
    consolidate(draft)
    if not (draft.entities or draft.events):
        return draft
    return await commit_extraction(
        db, AiCommit(world_id=scope, source_document_id=source_document_id, types=requested, text=text, result=draft)
    )
