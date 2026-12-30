"""Reconcile deterministic findings without losing the author's decisions."""

from dataclasses import asdict

from fastapi import APIRouter
from sqlalchemy import select

from app.db.session import DbSession
from app.models import Entity, Event, LintIssue, Relation
from app.schemas import LintIssueResponse, LintIssueUpdate, LintRunResponse
from app.services.archive import digest
from app.services.lore_linter import ENGINE_VERSION, build_lint_candidates
from app.services.world_service import resolve_world_id, save, scoped_record

router = APIRouter(prefix="/api/linter", tags=["Linter"])


@router.get("/issues", response_model=list[LintIssueResponse])
async def list_issues(
    world_id: str | None = None,
    resolved: bool | None = None,
    severity: str | None = None,
    *,
    db: DbSession,
):
    scope = await resolve_world_id(db, world_id)
    stmt = select(LintIssue).filter_by(world_id=scope).order_by(LintIssue.created_at.desc(), LintIssue.id)
    if resolved is not None:
        stmt = stmt.where(LintIssue.resolved == resolved)
    if severity:
        stmt = stmt.where(LintIssue.severity == severity)
    return (await db.scalars(stmt)).all()


def signature(issue) -> str:
    evidence = {key: value for key, value in issue.meta.items() if key != "engine"}
    return digest([issue.issue_type, issue.entity1_id, issue.entity2_id, evidence])


@router.post("/run", response_model=LintRunResponse)
async def run_lint(world_id: str | None = None, *, db: DbSession):
    scope = await resolve_world_id(db, world_id, write=True)

    async def load(model):
        return list(
            await db.scalars(
                select(model).filter_by(world_id=scope).order_by(model.id).execution_options(populate_existing=True)
            )
        )

    entities, relations = await load(Entity), await load(Relation)
    unknown = list(
        {key for edge in relations for key in (edge.source_id, edge.target_id)} - {item.id for item in entities}
    )
    # Determine whether a missing endpoint belongs to another world. Do not load its name or text.
    other_world_ids = set()
    for offset in range(0, len(unknown), 500):
        other_world_ids.update(await db.scalars(select(Entity.id).where(Entity.id.in_(unknown[offset : offset + 500]))))
    candidates = build_lint_candidates(scope, entities, relations, await load(Event), other_world_ids=other_world_ids)
    known = {}
    for item in await load(LintIssue):
        if item.meta.get("engine") == ENGINE_VERSION:
            key = signature(item)
            if key not in known or item.resolved:
                if key in known:
                    await db.delete(known[key])
                known[key] = item
            else:
                await db.delete(item)
    summary = {"error": 0, "warning": 0, "info": 0}
    for candidate in candidates:
        values = asdict(candidate)
        values["meta"]["engine"] = ENGINE_VERSION
        issue = known.pop(signature(candidate), None)
        if issue is None:
            issue = LintIssue(world_id=scope, **values)
            db.add(issue)
        elif issue.resolved:
            continue
        else:
            for key, value in values.items():
                setattr(issue, key, value)
        summary[candidate.severity] += 1
    for obsolete in known.values():
        if not obsolete.resolved:
            await db.delete(obsolete)
    await db.flush()
    # SQLite server-side timestamps can be expired after updates.
    current = [
        issue for issue in await load(LintIssue) if not issue.resolved and issue.meta.get("engine") == ENGINE_VERSION
    ]
    return LintRunResponse(issues=current, summary=summary)


@router.patch("/issues/{issue_id}", response_model=LintIssueResponse)
async def update_issue(issue_id: str, data: LintIssueUpdate, world_id: str | None = None, *, db: DbSession):
    issue = await scoped_record(db, LintIssue, issue_id, world_id, write=True)
    issue.resolved = data.resolved
    return await save(db, issue)
