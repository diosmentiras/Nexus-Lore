"""Editable relationships and a read model for the 3-D graph."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import DbSession
from app.models import Entity, Relation
from app.schemas import GraphResponse, RelationCreate, RelationResponse, RelationUpdate
from app.services.graph import build_graph
from app.services.world_service import resolve_world_id, save, scoped_record, scoped_update, validate_links

router = APIRouter(prefix="/api/relations", tags=["Relations"])


@router.get("", response_model=list[RelationResponse])
async def list_relations(
    world_id: str | None = None,
    source_id: str | None = None,
    target_id: str | None = None,
    relation_type: str | None = None,
    *,
    db: DbSession,
):
    scope = await resolve_world_id(db, world_id)
    stmt = select(Relation).filter_by(world_id=scope).order_by(Relation.created_at.desc(), Relation.id)
    if source_id:
        stmt = stmt.where(Relation.source_id == source_id)
    if target_id:
        stmt = stmt.where(Relation.target_id == target_id)
    if relation_type:
        stmt = stmt.where(Relation.relation_type == relation_type)
    return (await db.scalars(stmt)).all()


async def check_relation(db: AsyncSession, relation: Relation):
    if relation.source_id == relation.target_id:
        raise HTTPException(422, "关系的两端必须是不同的设定")
    await validate_links(
        db,
        relation.world_id,
        source_document_id=relation.source_document_id,
        entity_ids=[relation.source_id, relation.target_id],
    )


@router.post("", response_model=RelationResponse, status_code=201)
async def create_relation(data: RelationCreate, *, db: DbSession):
    values = data.model_dump()
    source = await scoped_record(db, Entity, data.source_id, data.world_id)
    values["world_id"] = await resolve_world_id(db, source.world_id, write=True)
    relation = Relation(**values)
    await check_relation(db, relation)
    return await save(db, relation)


@router.patch("/{relation_id}", response_model=RelationResponse)
async def update_relation(
    relation_id: str,
    data: RelationUpdate,
    world_id: str | None = None,
    *,
    db: DbSession,
):
    scope, values = scoped_update(data, world_id)
    relation = await scoped_record(db, Relation, relation_id, scope, write=True)
    with db.no_autoflush:
        for key, value in values.items():
            setattr(relation, key, value)
        await check_relation(db, relation)
    return await save(db, relation)


@router.delete("/{relation_id}", status_code=204)
async def delete_relation(relation_id: str, world_id: str | None = None, *, db: DbSession):
    relation = await scoped_record(db, Relation, relation_id, world_id, write=True)
    await db.delete(relation)
    await db.flush()


@router.get("/graph", response_model=GraphResponse)
async def get_graph(
    world_id: str | None = None,
    faction: str | None = None,
    relation_type: str | None = None,
    tag: str | None = None,
    include_documents: bool = False,
    *,
    db: DbSession,
):
    scope = await resolve_world_id(db, world_id)
    return await build_graph(db, scope, faction, relation_type, tag, include_documents)
