"""Explicit two-step import and guarded rollback."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.db.session import DbSession, begin_snapshot
from app.models import ImportBatch
from app.schemas.transfer import CommitImport, ImportRequest
from app.services.archive import apply_plan, digest, export_archive, rollback, snapshot
from app.services.importer import prepare_import
from app.services.wiki import wiki_zip
from app.services.world_service import require_world

router = APIRouter(prefix="/api", tags=["Data transfer"])


@router.get("/export")
async def export(world_id: str | None = None, *, db: DbSession):
    await begin_snapshot(db)
    return await export_archive(db, world_id)


@router.get("/export/wiki", response_class=Response)
async def export_wiki(world_id: str, *, db: DbSession):
    await begin_snapshot(db)
    archive = await export_archive(db, world_id)
    content = await run_in_threadpool(wiki_zip, archive, world_id)
    slug = archive["worlds"][0]["slug"]
    return Response(
        content,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{slug}-wiki.zip"',
            "Cache-Control": "no-store",
        },
    )


async def preview(db: AsyncSession, data: ImportRequest, write: bool):
    await require_world(db, data.world_id, write=write)
    plan, _ = prepare_import(data, await snapshot(db, data.world_id))
    token_data = digest(data.model_dump(mode="json", exclude={"token"}))
    return plan, plan.preview(token_data)


@router.post("/imports/preview")
async def preview_import(data: ImportRequest, *, db: DbSession):
    await begin_snapshot(db)
    _, report = await preview(db, data, False)
    return report


@router.post("/imports/commit")
async def commit_import(data: CommitImport, *, db: DbSession):
    plan, report = await preview(db, data, True)
    if data.token != report["token"]:
        raise HTTPException(409, "世界、备份或合并策略已有变化，请重新预览")
    batch = await apply_plan(db, data.world_id, plan)
    return {**report, "batch_id": batch.id if batch else None}


@router.get("/imports")
async def history(world_id: str, *, db: DbSession):
    await require_world(db, world_id)
    rows = await db.execute(
        select(
            ImportBatch.id,
            ImportBatch.source_name,
            ImportBatch.strategy,
            ImportBatch.counts,
            ImportBatch.rolled_back,
            ImportBatch.created_at,
        )
        .where(ImportBatch.world_id == world_id)
        .order_by(ImportBatch.created_at.desc(), ImportBatch.id.desc())
    )
    return rows.mappings().all()


@router.post("/imports/{batch_id}/rollback")
async def undo(world_id: str, batch_id: str, *, db: DbSession):
    await rollback(db, world_id, batch_id)
    return {"rolled_back": True, "batch_id": batch_id}
