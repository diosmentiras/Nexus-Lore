"""Lore records, with a compact catalog for pickers and card grids."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import or_, select

from app.db.session import DbSession
from app.models import Entity
from app.schemas import EntityCreate, EntityResponse, EntityUpdate
from app.services.records import contains_value, document_ids, remove_entity
from app.services.world_service import resolve_world_id, save, scoped_record, scoped_update, validate_links

router = APIRouter(prefix="/api/entities", tags=["Entities"])


@router.get("", response_model=list[EntityResponse])
async def list_entities(
    world_id: str | None = None,
    type: str | None = None,
    search: str | None = None,
    tag: str | None = None,
    faction_id: str | None = None,
    source_document_id: str | None = None,
    *,
    db: DbSession,
):
    scope = await resolve_world_id(db, world_id)
    stmt = select(Entity).where(Entity.world_id == scope).order_by(Entity.updated_at.desc(), Entity.name, Entity.id)
    if type:
        stmt = stmt.where(Entity.entity_type == type)
    if search:
        stmt = stmt.where(
            or_(Entity.name.icontains(search, autoescape=True), Entity.summary.icontains(search, autoescape=True))
        )
    if tag:
        stmt = stmt.where(contains_value(db, Entity.tags, tag))
    if faction_id:
        stmt = stmt.where(Entity.faction_id == faction_id)
    if source_document_id:
        stmt = stmt.where(Entity.source_document_id == source_document_id)
    return (await db.scalars(stmt)).all()


@router.get("/catalog")
async def catalog(world_id: str, source_document_id: str | None = None, *, db: DbSession):
    await resolve_world_id(db, world_id)
    rows = await db.execute(
        select(
            Entity.id,
            Entity.name,
            Entity.entity_type,
            Entity.tags,
            Entity.summary,
            Entity.faction_id,
            Entity.source_document_id,
            Entity.extracted_by_ai,
            *([Entity.meta] if source_document_id else []),
        )
        .where(Entity.world_id == world_id)
        .order_by(Entity.updated_at.desc(), Entity.name, Entity.id)
    )
    if not source_document_id:
        return rows.mappings().all()
    return [
        {key: value for key, value in row.items() if key != "meta"}
        for row in rows.mappings()
        if source_document_id in document_ids(row.source_document_id, row.meta)
    ]


@router.get("/{entity_id}", response_model=EntityResponse)
async def get_entity(entity_id: str, world_id: str | None = None, *, db: DbSession):
    return await scoped_record(db, Entity, entity_id, world_id)


@router.post("", response_model=EntityResponse, status_code=201)
async def create_entity(data: EntityCreate, *, db: DbSession):
    values = data.model_dump()
    scope = values["world_id"] = await resolve_world_id(db, data.world_id, write=True)
    await validate_links(db, scope, source_document_id=data.source_document_id, faction_id=data.faction_id)
    return await save(db, Entity(**values))


@router.patch("/{entity_id}", response_model=EntityResponse)
async def update_entity(entity_id: str, data: EntityUpdate, world_id: str | None = None, *, db: DbSession):
    scope, values = scoped_update(data, world_id)
    entity = await scoped_record(db, Entity, entity_id, scope, write=True)
    await validate_links(
        db, entity.world_id, source_document_id=data.source_document_id, faction_id=data.faction_id, self_id=entity_id
    )
    leaving_faction = entity.entity_type == "faction" and data.entity_type not in (None, "faction")
    if leaving_faction and await db.scalar(
        select(Entity.id).filter_by(world_id=entity.world_id, faction_id=entity_id).limit(1)
    ):
        raise HTTPException(409, "该势力仍有成员，解除归属后方可修改类型")
    for key, value in values.items():
        setattr(entity, key, value)
    return await save(db, entity)


@router.delete("/{entity_id}", status_code=204)
async def delete_entity(entity_id: str, world_id: str | None = None, *, db: DbSession):
    entity = await scoped_record(db, Entity, entity_id, world_id, write=True)
    await remove_entity(db, entity)
