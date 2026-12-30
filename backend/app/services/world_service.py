from __future__ import annotations

from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import lock_world
from app.models import Base, Entity, SourceDocument, World

DEFAULT_WORLD_SLUG = "default"
T = TypeVar("T", bound=Base)


async def ensure_default_world(db: AsyncSession) -> World:
    world = await db.scalar(select(World).where(World.slug == DEFAULT_WORLD_SLUG))
    if not world:
        world = World(name="默认世界观", slug=DEFAULT_WORLD_SLUG, description="未指定归属时使用的默认设定集。")
        db.add(world)
        await db.flush()
    return world


async def require_world(db: AsyncSession, world_id: str, *, write: bool = False) -> World:
    world = await lock_world(db, world_id) if write else await db.get(World, world_id)
    if not world:
        raise HTTPException(404, "世界不存在")
    return world


async def resolve_world_id(db: AsyncSession, world_id: str | None, *, write: bool = False) -> str:
    if world_id is None:
        world_id = (await ensure_default_world(db)).id
    return (await require_world(db, world_id, write=write)).id


async def scoped_record(
    db: AsyncSession, model: type[T], record_id: str, world_id: str | None, *, write: bool = False
) -> T:
    """Support legacy direct links by ID. When supplied, the world is always authoritative."""
    if world_id is None and write:
        world_id = await db.scalar(select(model.world_id).where(model.id == record_id))
    if write and world_id:
        await require_world(db, world_id, write=True)
    record = await db.get(model, record_id, populate_existing=write)
    if not record or (world_id is not None and record.world_id != world_id):
        raise HTTPException(404, "当前世界中找不到这条记录")
    return record


async def validate_links(
    db: AsyncSession,
    world_id: str,
    *,
    source_document_id: str | None = None,
    entity_ids: list[str] | None = None,
    faction_id: str | None = None,
    self_id: str | None = None,
):
    if source_document_id is not None:
        await scoped_record(db, SourceDocument, source_document_id, world_id)
    if faction_id is not None:
        faction = await scoped_record(db, Entity, faction_id, world_id)
        if faction.id == self_id or faction.entity_type != "faction":
            raise HTTPException(422, "所属势力必须是本世界中的另一个势力")
    if entity_ids:
        ids = set(entity_ids)
        found = set(await db.scalars(select(Entity.id).where(Entity.world_id == world_id, Entity.id.in_(ids))))
        if found != ids:
            raise HTTPException(422, "存在失效或跨世界的实体引用")


def scoped_update(data, world_id: str | None) -> tuple[str | None, dict]:
    values = data.model_dump(exclude_unset=True, by_alias=True)
    scope = values.pop("world_id", world_id)
    if (world_id and scope != world_id) or ("world_id" in data.model_fields_set and not scope):
        raise HTTPException(422, "不能将记录移动到其他世界")
    return scope, values


async def save(db: AsyncSession, record: T) -> T:
    db.add(record)
    await db.flush()
    await db.refresh(record)
    return record
