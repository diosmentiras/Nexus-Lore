"""Cancellable extraction streams produce previews only. Only a commit writes data."""

from __future__ import annotations

import asyncio
import json
from contextlib import suppress
from dataclasses import dataclass
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.db.session import DbSession
from app.schemas import AiCommit, AiExtractRequest, AiExtractResponse
from app.services.ai_service import ProviderError, ai_service
from app.services.extraction_service import analyze_and_persist, commit_extraction, extract_steps, validate_source
from app.services.world_service import resolve_world_id

router = APIRouter(prefix="/api/extract", tags=["AI Extract"])


@dataclass
class Job:
    world_id: str
    cancelled: bool = False
    pending: asyncio.Task | None = None

    def cancel(self):
        self.cancelled = True
        if self.pending and not self.pending.done():
            self.pending.cancel()


jobs: dict[str, Job] = {}


@router.get("/status")
async def ai_status():
    return ai_service.public_config()


@router.post("/test")
async def test_ai_connection():
    return await ai_service.test_connection()


def validate_provider(data: AiExtractRequest):
    if data.provider and data.provider != ai_service.provider:
        raise HTTPException(422, "请求的模型服务与后端配置不一致")


@router.post("", response_model=AiExtractResponse)
async def ai_extract(data: AiExtractRequest, *, db: DbSession):
    validate_provider(data)
    return await analyze_and_persist(
        db, text=data.text, world_id=data.world_id, source_document_id=data.source_document_id, types=data.types
    )


def frame(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


async def stream_preview(request: Request, scope: str, data: AiExtractRequest):
    task_id = str(uuid4())
    job = jobs[task_id] = Job(scope)
    steps = extract_steps(data.text, data.types)
    try:
        yield frame("start", {"task_id": task_id, "world_id": scope})
        while not job.cancelled:
            job.pending = asyncio.create_task(anext(steps))
            while not job.pending.done():
                done, _ = await asyncio.wait({job.pending}, timeout=2)
                if not done:
                    if await request.is_disconnected():
                        return
                    yield ": heartbeat\n\n"
            if job.cancelled:
                break
            event, payload = job.pending.result()
            yield frame(event, payload)
            if event == "preview":
                return
        yield frame("cancelled", {"task_id": task_id})
    except ProviderError as exc:
        yield frame("error", {"detail": str(exc)})
    finally:
        jobs.pop(task_id, None)
        job.cancel()
        if job.pending:
            with suppress(asyncio.CancelledError, ProviderError, StopAsyncIteration):
                await job.pending
        await steps.aclose()


@router.post("/stream", response_class=StreamingResponse)
async def stream(data: AiExtractRequest, request: Request, *, db: DbSession):
    validate_provider(data)
    scope = await resolve_world_id(db, data.world_id)
    await validate_source(db, scope, data.source_document_id, data.text)
    return StreamingResponse(
        stream_preview(request, scope, data),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-store, no-transform", "X-Accel-Buffering": "no"},
    )


@router.delete("/tasks/{task_id}", status_code=204)
async def cancel(task_id: str, world_id: str):
    job = jobs.get(task_id)
    if not job or job.world_id != world_id:
        raise HTTPException(404, "该世界没有此运行中的任务")
    job.cancel()


@router.post("/commit", response_model=AiExtractResponse)
async def commit(data: AiCommit, *, db: DbSession):
    return await commit_extraction(db, data)
