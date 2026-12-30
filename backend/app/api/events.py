"""Chronicle CRUD and human review of relative time expressions."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import DbSession
from app.models import Event
from app.schemas import EventCreate, EventResponse, EventUpdate, ReviewDecision
from app.services.chronology import apply_decision, build_queue, event_sort_key, order_for, parse_date, proposed_date
from app.services.records import contains_value
from app.services.world_service import (
    require_world,
    resolve_world_id,
    save,
    scoped_record,
    scoped_update,
    validate_links,
)

router = APIRouter(prefix="/api/events", tags=["Events"])


async def world_events(db: AsyncSession, world_id: str):
    return sorted(await db.scalars(select(Event).where(Event.world_id == world_id)), key=event_sort_key)


@router.get("", response_model=list[EventResponse])
async def list_events(
    world_id: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    tag: str | None = None,
    entity_id: str | None = None,
    source_document_id: str | None = None,
    *,
    db: DbSession,
):
    scope = await resolve_world_id(db, world_id)
    stmt = select(Event).where(Event.world_id == scope)
    if tag:
        stmt = stmt.where(contains_value(db, Event.tags, tag))
    if entity_id:
        stmt = stmt.where(contains_value(db, Event.entity_ids, entity_id))
    if source_document_id:
        stmt = stmt.where(Event.source_document_id == source_document_id)
    lower, upper = parse_date(date_from), parse_date(date_to)
    if (date_from and not lower) or (date_to and not upper) or (lower and upper and lower.order > upper.end):
        raise HTTPException(422, "时间区间无效")
    events = await db.scalars(stmt)
    if lower or upper:
        events = [
            event
            for event in events
            if (value := parse_date(event.date))
            and (not lower or value.end >= lower.order)
            and (not upper or value.order <= upper.end)
        ]
    return sorted(events, key=event_sort_key)


@router.get("/review")
async def review_queue(world_id: str, *, db: DbSession):
    await require_world(db, world_id)
    return build_queue(await world_events(db, world_id))


@router.get("/{event_id}/suggest")
async def suggest(event_id: str, world_id: str, anchor_id: str, *, db: DbSession):
    event = await scoped_record(db, Event, event_id, world_id)
    proposal = proposed_date(await world_events(db, world_id), event, anchor_id)
    return {"suggested_date": proposal.label if proposal else None}


@router.patch("/{event_id}/review", response_model=EventResponse)
async def review(event_id: str, world_id: str, data: ReviewDecision, *, db: DbSession):
    event = await scoped_record(db, Event, event_id, world_id, write=True)
    apply_decision(await world_events(db, world_id), event, data)
    return await save(db, event)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(event_id: str, world_id: str | None = None, *, db: DbSession):
    return await scoped_record(db, Event, event_id, world_id)


@router.post("", response_model=EventResponse, status_code=201)
async def create_event(data: EventCreate, *, db: DbSession):
    values = data.model_dump()
    scope = values["world_id"] = await resolve_world_id(db, data.world_id, write=True)
    await validate_links(db, scope, source_document_id=data.source_document_id, entity_ids=data.entity_ids)
    values["entity_ids"] = list(dict.fromkeys(data.entity_ids))
    return await save(db, Event(**values, date_order=order_for(data.date)))


@router.patch("/{event_id}", response_model=EventResponse)
async def update_event(event_id: str, data: EventUpdate, world_id: str | None = None, *, db: DbSession):
    scope, values = scoped_update(data, world_id)
    event = await scoped_record(db, Event, event_id, scope, write=True)
    await validate_links(db, event.world_id, source_document_id=data.source_document_id, entity_ids=data.entity_ids)
    if "date" in values and values["date"] != event.date:
        event.date_order = order_for(values["date"])
        event.meta = {key: val for key, val in event.meta.items() if key != "time_review"}
    if "entity_ids" in values:
        values["entity_ids"] = list(dict.fromkeys(values["entity_ids"]))
    for key, value in values.items():
        setattr(event, key, value)
    return await save(db, event)


@router.delete("/{event_id}", status_code=204)
async def delete_event(event_id: str, world_id: str | None = None, *, db: DbSession):
    event = await scoped_record(db, Event, event_id, world_id, write=True)
    await db.delete(event)
    await db.flush()
