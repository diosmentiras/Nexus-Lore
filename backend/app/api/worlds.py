"""World set management API"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.db.session import DbSession
from app.models import World
from app.schemas import WorldCreate, WorldResponse, WorldUpdate
from app.services.world_service import DEFAULT_WORLD_SLUG, require_world

router = APIRouter(prefix="/api/worlds", tags=["Worlds"])


@router.get("", response_model=list[WorldResponse])
async def list_worlds(*, db: DbSession):
    return (await db.scalars(select(World).order_by(World.name, World.id))).all()


@router.get("/{world_id}", response_model=WorldResponse)
async def get_world(world_id: str, *, db: DbSession):
    return await require_world(db, world_id)


@router.post("", response_model=WorldResponse, status_code=201)
async def create_world(data: WorldCreate, *, db: DbSession):
    existing = (await db.execute(select(World).where(World.slug == data.slug))).scalar_one_or_none()
    if existing:
        raise HTTPException(409, "此世界标识已被使用，请换一个标识")
    world = World(**data.model_dump(by_alias=True))
    db.add(world)
    await db.flush()
    await db.refresh(world)
    return world


@router.patch("/{world_id}", response_model=WorldResponse)
async def update_world(world_id: str, data: WorldUpdate, *, db: DbSession):
    world = await require_world(db, world_id, write=True)

    update = data.model_dump(exclude_unset=True, by_alias=True)
    if "slug" in update:
        if world.slug == DEFAULT_WORLD_SLUG and update["slug"] != world.slug:
            raise HTTPException(400, "默认世界的标识不可修改")
        existing = (
            await db.execute(select(World).where(World.slug == update["slug"], World.id != world_id))
        ).scalar_one_or_none()
        if existing:
            raise HTTPException(409, "此世界标识已被使用，请换一个标识")

    for key, val in update.items():
        setattr(world, key, val)
    await db.flush()
    await db.refresh(world)
    return world


@router.delete("/{world_id}", status_code=204)
async def delete_world(world_id: str, *, db: DbSession):
    world = await require_world(db, world_id, write=True)
    if world.slug == DEFAULT_WORLD_SLUG:
        raise HTTPException(400, "不能删除默认世界")
    await db.delete(world)
    await db.flush()
