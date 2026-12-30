"""FastAPI 应用入口"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError

from app.api import documents, entities, events, extract, linter, misc, relations, transfer, worlds
from app.config import settings
from app.db.session import async_session, engine
from app.models import Base, Entity, Event, SourceDocument
from app.services.ai_service import ProviderError
from app.services.world_service import ensure_default_world


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期 — 启动时创建数据库表"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        await conn.run_sync(_ensure_covering_indexes)
    async with async_session() as session:
        await ensure_default_world(session)
        await session.commit()
    try:
        yield
    finally:
        await engine.dispose()


def _ensure_covering_indexes(connection):
    """Add performance indexes to databases created by earlier releases."""
    for table in (SourceDocument.__table__, Entity.__table__, Event.__table__):
        for index in table.indexes:
            index.create(connection, checkfirst=True)


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    lifespan=lifespan,
)

# CORS — 允许前端跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(worlds.router)
app.include_router(documents.router)
app.include_router(entities.router)
app.include_router(relations.router)
app.include_router(events.router)
app.include_router(linter.router)
app.include_router(extract.router)
app.include_router(misc.router)
app.include_router(transfer.router)


@app.get("/health")
async def health():
    return {"status": "ok", "app": settings.app_name}


@app.exception_handler(ProviderError)
async def provider_failure(_, exc):
    return JSONResponse(status_code=502, content={"detail": str(exc)})


@app.exception_handler(IntegrityError)
async def conflict(_, exc):
    return JSONResponse(status_code=409, content={"detail": "存在重复标识、来源链接或关联冲突，操作已撤销"})


@app.exception_handler(DataError)
async def invalid_data(_, exc):
    return JSONResponse(status_code=422, content={"detail": "标识或字段格式无效"})
