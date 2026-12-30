"""Project structured facts and evidence links without fetching document bodies."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Entity, Relation, SourceDocument
from app.schemas import GraphLink, GraphNode, GraphResponse
from app.services.records import contains_value, document_ids

COLORS = {
    "character": "#57e5d0",
    "faction": "#ee99c1",
    "item": "#f7c575",
    "location": "#95caff",
    "event": "#e69a64",
    "containment": "#f08787",
    "world": "#e8effa",
    "source": "#b499ff",
}
EDGE_COLORS = {"ally": "#68daba", "hostile": "#ff747f", "member": "#b499ff", "appears_in": "#847abc"}


async def build_graph(
    db: AsyncSession,
    world_id: str,
    faction: str | None,
    relation_type: str | None,
    tag: str | None,
    include_documents: bool,
) -> GraphResponse:
    stmt = select(Entity).where(Entity.world_id == world_id).order_by(Entity.id)
    if faction:
        stmt = stmt.where(Entity.faction_id == faction)
    if tag:
        stmt = stmt.where(contains_value(db, Entity.tags, tag))
    entities = list(await db.scalars(stmt))
    ids = {entity.id for entity in entities}
    nodes = [
        GraphNode(
            id=e.id,
            name=e.name,
            entity_type=e.entity_type,
            color=COLORS.get(e.entity_type),
            faction=e.faction_id,
            summary=e.summary,
            tags=e.tags,
            canonical_name=e.meta.get("canonical_name") if isinstance(e.meta.get("canonical_name"), str) else None,
        )
        for e in entities
    ]
    links: list[GraphLink] = []
    memberships = set()
    for rel in await db.scalars(select(Relation).where(Relation.world_id == world_id).order_by(Relation.id)):
        if (
            rel.source_id not in ids
            or rel.target_id not in ids
            or (relation_type and rel.relation_type != relation_type)
        ):
            continue
        links.append(
            GraphLink(
                relation_id=rel.id,
                source=rel.source_id,
                target=rel.target_id,
                relation_type=rel.relation_type,
                label=rel.label,
                color=EDGE_COLORS.get(rel.relation_type, "#70869e"),
                date_start=rel.date_start,
                date_end=rel.date_end,
            )
        )
        if rel.relation_type == "member":
            memberships.add((rel.source_id, rel.target_id))

    if relation_type in (None, "member"):
        for entity in entities:
            if entity.faction_id in ids and (entity.id, entity.faction_id) not in memberships:
                links.append(
                    GraphLink(
                        source=entity.id,
                        target=entity.faction_id,
                        relation_type="member",
                        label="所属势力",
                        color=EDGE_COLORS["member"],
                    )
                )

    if include_documents and relation_type in (None, "appears_in"):
        docs = await db.execute(
            select(
                SourceDocument.id,
                SourceDocument.title,
                SourceDocument.status,
                SourceDocument.url,
                SourceDocument.analysis_summary,
            ).where(SourceDocument.world_id == world_id)
        )
        by_id = {doc.id: doc for doc in docs}
        used = set()
        for entity in entities:
            related = document_ids(entity.source_document_id, entity.meta)
            for key in sorted(related.intersection(by_id)):
                used.add(key)
                links.append(
                    GraphLink(
                        source=entity.id,
                        target=key,
                        relation_type="appears_in",
                        label="出现于",
                        color=EDGE_COLORS["appears_in"],
                    )
                )
        for key in sorted(used):
            doc = by_id[key]
            nodes.append(
                GraphNode(
                    id=doc.id,
                    name=doc.title,
                    entity_type="source",
                    size=10,
                    color=COLORS["source"] if doc.status != "missing" else "#ff747f",
                    summary=doc.analysis_summary,
                    url=doc.url,
                    status=doc.status,
                    tags=["来源文章"],
                )
            )
    return GraphResponse(nodes=nodes, links=links)
