"""Source document import API"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import and_, case, func, or_, select

from app.db.session import DbSession
from app.models import SourceDocument
from app.schemas import (
    AiExtractResponse,
    SourceDocumentCatalog,
    SourceDocumentCatalogItem,
    SourceDocumentCreate,
    SourceDocumentResponse,
    SourceDocumentUpdate,
)
from app.services.extraction_service import analyze_and_persist
from app.services.records import content_hash, remove_document
from app.services.world_service import require_world, resolve_world_id, save, scoped_record

router = APIRouter(prefix="/api/documents", tags=["Source Documents"])


@router.get("", response_model=list[SourceDocumentResponse])
async def list_documents(
    world_id: str | None = Query(None),
    status: str | None = Query(None),
    source_site: str | None = Query(None),
    *,
    db: DbSession,
):
    stmt = select(SourceDocument).order_by(SourceDocument.updated_at.desc())
    stmt = stmt.where(SourceDocument.world_id == await resolve_world_id(db, world_id))
    if status:
        stmt = stmt.where(SourceDocument.status == status)
    if source_site:
        stmt = stmt.where(SourceDocument.source_site == source_site)
    result = await db.execute(stmt)
    return result.scalars().all()


@router.get("/catalog", response_model=SourceDocumentCatalog)
async def document_catalog(
    world_id: str = Query(...),
    status: str | None = Query(None),
    search: str | None = Query(None, max_length=120),
    search_content: bool = Query(False),
    page: int = Query(1, ge=1),
    page_size: int = Query(30, ge=1, le=100),
    *,
    db: DbSession,
):
    """Return document metadata without loading article bodies."""
    await require_world(db, world_id)
    filters = [SourceDocument.world_id == world_id]
    if status:
        filters.append(SourceDocument.status == status)
    term = (search or "").strip()
    columns = []
    ranking = []
    if term:
        by_title = SourceDocument.title.icontains(term, autoescape=True)
        if search_content:
            # instr / strpos interpret %, _ and other punctuation literally.
            # Return only a window around the first match, never a list of full texts.
            locate = func.strpos if db.get_bind().dialect.name == "postgresql" else func.instr
            position = locate(func.lower(SourceDocument.content), func.lower(term))
            by_body = and_(SourceDocument.status != "missing", position > 0)
            start = case((position > 30, position - 30), else_=1)
            excerpt = func.substr(SourceDocument.content, start, len(term) + 78)
            columns.append(case((by_body, excerpt)).label("match_excerpt"))
            filters.append(or_(by_title, by_body))
            ranking.append(case((by_title, 0), else_=1))
        else:
            filters.append(by_title)

    total = (await db.execute(select(func.count(SourceDocument.id)).where(*filters))).scalar() or 0
    status_rows = (
        await db.execute(
            select(SourceDocument.status, func.count(SourceDocument.id))
            .where(SourceDocument.world_id == world_id)
            .group_by(SourceDocument.status)
        )
    ).all()
    rows = (
        (
            await db.execute(
                select(
                    SourceDocument.id,
                    SourceDocument.world_id,
                    SourceDocument.title,
                    SourceDocument.url,
                    SourceDocument.source_site,
                    SourceDocument.status,
                    SourceDocument.analysis_summary,
                    SourceDocument.meta,
                    SourceDocument.updated_at,
                    *columns,
                )
                .where(*filters)
                .order_by(*ranking, SourceDocument.updated_at.desc(), SourceDocument.title.asc(), SourceDocument.id)
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        .mappings()
        .all()
    )

    return SourceDocumentCatalog(
        items=[SourceDocumentCatalogItem.model_validate(dict(row)) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
        status_counts={row_status: count for row_status, count in status_rows},
    )


@router.get("/choices")
async def source_choices(world_id: str, *, db: DbSession):
    await require_world(db, world_id)
    rows = await db.execute(
        select(SourceDocument.id, SourceDocument.title, SourceDocument.status)
        .where(SourceDocument.world_id == world_id)
        .order_by(SourceDocument.title)
    )
    return rows.mappings().all()


@router.get("/{document_id}", response_model=SourceDocumentResponse)
async def get_document(document_id: str, world_id: str | None = None, *, db: DbSession):
    return await scoped_record(db, SourceDocument, document_id, world_id)


@router.post("", response_model=SourceDocumentResponse, status_code=201)
async def create_document(data: SourceDocumentCreate, *, db: DbSession):
    await require_world(db, data.world_id, write=True)
    return await save(db, SourceDocument(**data.model_dump(), content_hash=content_hash(data.content)))


@router.patch("/{document_id}", response_model=SourceDocumentResponse)
async def update_document(document_id: str, data: SourceDocumentUpdate, world_id: str | None = None, *, db: DbSession):
    document = await scoped_record(db, SourceDocument, document_id, world_id, write=True)
    fields = data.model_dump(exclude_unset=True)
    if "content" in fields and fields["content"] != document.content:
        fields["content_hash"] = content_hash(fields["content"])
        fields.setdefault("status", "imported")
        fields.setdefault("analysis_summary", None)
    for key, value in fields.items():
        setattr(document, key, value)
    return await save(db, document)


@router.post("/{document_id}/analyze", response_model=AiExtractResponse)
async def analyze_document(document_id: str, world_id: str | None = None, *, db: DbSession):
    document = await scoped_record(db, SourceDocument, document_id, world_id)
    if document.status == "missing":
        raise HTTPException(422, "请先补充来源正文")
    return await analyze_and_persist(
        db, text=document.content, world_id=document.world_id, source_document_id=document.id
    )


@router.delete("/{document_id}", status_code=204)
async def delete_document(document_id: str, world_id: str | None = None, *, db: DbSession):
    document = await scoped_record(db, SourceDocument, document_id, world_id, write=True)
    await remove_document(db, document)
