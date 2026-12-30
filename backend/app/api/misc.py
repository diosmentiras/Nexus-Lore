"""Dashboard & Export API"""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import String, case, cast, func, select
from sqlalchemy.orm import aliased

from app.db.session import DbSession
from app.models import Entity, Event, LintIssue, Relation, SourceDocument, World
from app.schemas import DashboardOverview, DashboardStats, DashboardWorldSummary
from app.services.world_service import require_world

router = APIRouter(prefix="/api", tags=["Dashboard"])


@router.get("/version")
async def get_version():
    """获取 Nexus-Lore 版本信息"""
    return {
        "name": "Nexus-Lore",
        "version": "0.3.0",
        "description": "Lore as Data — 自托管世界观构建终端",
        "tagline": "设定即数据",
    }


@router.get("/dashboard", response_model=DashboardStats)
async def get_dashboard(world_id: str | None = None, *, db: DbSession):
    """获取 Dashboard 统计数据"""
    if world_id is not None:
        await require_world(db, world_id)
    stmt = select(Entity.entity_type, func.count()).group_by(Entity.entity_type)
    if world_id:
        stmt = stmt.where(Entity.world_id == world_id)
    counts = dict((await db.execute(stmt)).all())

    # The graph also shows faction memberships without an explicit relation.
    faction = aliased(Entity)
    implied = (
        select(func.count(Entity.id))
        .join(faction, (Entity.faction_id == faction.id) & (Entity.world_id == faction.world_id))
        .where(
            ~select(Relation.id)
            .where(
                Relation.world_id == Entity.world_id,
                Relation.source_id == Entity.id,
                Relation.target_id == Entity.faction_id,
                Relation.relation_type == "member",
            )
            .exists()
        )
    )
    rel_stmt = select(func.count(Relation.id))
    event_stmt = select(func.count(Event.id))
    issue_stmt = select(func.count(LintIssue.id)).where(LintIssue.resolved.is_(False))
    if world_id:
        implied = implied.where(Entity.world_id == world_id)
        rel_stmt = rel_stmt.where(Relation.world_id == world_id)
        event_stmt = event_stmt.where(Event.world_id == world_id)
        issue_stmt = issue_stmt.where(LintIssue.world_id == world_id)

    rel_count = (await db.execute(rel_stmt)).scalar() or 0
    event_count = (await db.execute(event_stmt)).scalar() or 0
    issue_count = (await db.execute(issue_stmt)).scalar() or 0

    return DashboardStats(
        characters=counts.get("character", 0),
        factions=counts.get("faction", 0),
        items=counts.get("item", 0),
        relations=rel_count,
        implied_memberships=await db.scalar(implied) or 0,
        events=event_count,
        issues=issue_count,
    )


@router.get("/dashboard/overview", response_model=DashboardOverview)
async def get_dashboard_overview(*, db: DbSession):
    """Return compact global counts and per-world navigation data."""
    document_counts = (
        select(
            SourceDocument.world_id.label("world_id"),
            func.count(SourceDocument.id).label("document_count"),
            func.sum(case((SourceDocument.status != "missing", 1), else_=0)).label("available_document_count"),
        )
        .group_by(SourceDocument.world_id)
        .subquery()
    )
    entity_counts = (
        select(
            Entity.world_id.label("world_id"),
            func.count(Entity.id).label("entity_count"),
            func.max(case((Entity.entity_type == "world", cast(Entity.id, String)), else_=None)).label("dossier_id"),
        )
        .group_by(Entity.world_id)
        .subquery()
    )
    event_counts = (
        select(Event.world_id.label("world_id"), func.count(Event.id).label("event_count"))
        .group_by(Event.world_id)
        .subquery()
    )
    world_rows = (
        await db.execute(
            select(
                World,
                func.coalesce(document_counts.c.document_count, 0),
                func.coalesce(document_counts.c.available_document_count, 0),
                func.coalesce(entity_counts.c.entity_count, 0),
                func.coalesce(event_counts.c.event_count, 0),
                entity_counts.c.dossier_id,
            )
            .outerjoin(document_counts, document_counts.c.world_id == World.id)
            .outerjoin(entity_counts, entity_counts.c.world_id == World.id)
            .outerjoin(event_counts, event_counts.c.world_id == World.id)
            .order_by(func.coalesce(document_counts.c.document_count, 0).desc(), World.name.asc())
        )
    ).all()

    async def count(stmt):
        return (await db.execute(stmt)).scalar() or 0

    document_count = await count(select(func.count(SourceDocument.id)))
    missing_count = await count(select(func.count(SourceDocument.id)).where(SourceDocument.status == "missing"))
    issue_count = await count(select(func.count(LintIssue.id)).where(LintIssue.resolved.is_(False)))

    return DashboardOverview(
        worlds=len(world_rows),
        documents=document_count,
        available_documents=document_count - missing_count,
        missing_documents=missing_count,
        lore=await count(select(func.count(Entity.id))),
        relations=await count(select(func.count(Relation.id))),
        events=await count(select(func.count(Event.id))),
        issues=issue_count,
        world_summaries=[
            DashboardWorldSummary(
                id=str(world.id),
                name=world.name,
                slug=world.slug,
                description=world.description,
                source_url=world.source_url,
                document_count=document_count,
                available_document_count=available_document_count,
                entity_count=entity_count,
                event_count=event_count,
                dossier_id=str(dossier_id) if dossier_id else None,
            )
            for world, document_count, available_document_count, entity_count, event_count, dossier_id in world_rows
        ],
    )
