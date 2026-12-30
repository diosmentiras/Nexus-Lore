"""Public contracts shared by CRUD endpoints, AI review and portable archives."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.services.records import public_url

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Slug = Annotated[str, StringConstraints(min_length=1, max_length=120, pattern=r"^[a-z0-9][a-z0-9-]*$")]
DateLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
EntityType = Literal["character", "faction", "item", "location", "event", "containment", "world"]
RelationType = Literal["ally", "hostile", "neutral", "member", "owns", "located_at", "other"]
ExtractType = Literal["character", "faction", "item", "location", "event", "containment"]
CharacterField = Literal[
    "aliases", "role", "appearance", "personality", "motivation", "conflict", "abilities", "voice", "arc"
]
Json = dict[str, Any]


def validate_url(value: str) -> str | None:
    if value.strip() and not public_url(value):
        raise ValueError("请输入有效的 http 或 https 地址")
    return public_url(value)


WebLink = Annotated[str, AfterValidator(validate_url)]


class ApiModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Stored(ApiModel):
    id: str
    created_at: datetime
    updated_at: datetime


class Patch(ApiModel):
    model_config = ConfigDict(extra="forbid")

    @field_validator(
        "name",
        "slug",
        "title",
        "status",
        "content",
        "entity_type",
        "meta",
        "tags",
        "entity_ids",
        "relation_type",
        "source_id",
        "target_id",
        check_fields=False,
    )
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("该字段不可为 null")
        return value


class WorldCreate(ApiModel):
    name: Title
    slug: Slug
    description: str | None = None
    source_url: WebLink | None = None
    meta: Json = Field(default_factory=dict)


class WorldUpdate(Patch):
    name: Title | None = None
    slug: Slug | None = None
    description: str | None = None
    source_url: WebLink | None = None
    meta: Json | None = None


class WorldResponse(WorldCreate, Stored):
    pass


class SourceDocumentCreate(ApiModel):
    world_id: str
    title: Title
    url: WebLink | None = None
    source_site: str | None = Field(None, max_length=120)
    content: str = Field(min_length=1, pattern=r"\S")
    status: str = Field("imported", min_length=1, max_length=30)
    analysis_summary: str | None = None
    meta: Json = Field(default_factory=dict)


class SourceDocumentUpdate(Patch):
    title: Title | None = None
    url: WebLink | None = None
    source_site: str | None = Field(None, max_length=120)
    content: str | None = Field(None, min_length=1, pattern=r"\S")
    status: str | None = Field(None, min_length=1, max_length=30)
    analysis_summary: str | None = None
    meta: Json | None = None


class SourceDocumentResponse(SourceDocumentCreate, Stored):
    content_hash: str | None = None


class SourceDocumentCatalogItem(ApiModel):
    match_excerpt: str | None = None
    id: str
    world_id: str
    title: str
    url: str | None = None
    source_site: str | None = None
    status: str
    analysis_summary: str | None = None
    meta: Json = Field(default_factory=dict)
    updated_at: datetime


class SourceDocumentCatalog(ApiModel):
    items: list[SourceDocumentCatalogItem]
    total: int
    page: int
    page_size: int
    status_counts: dict[str, int] = Field(default_factory=dict)


class Scoped(ApiModel):
    world_id: str | None = None
    source_document_id: str | None = None


class EntityCreate(Scoped):
    name: Title
    entity_type: EntityType
    faction_id: str | None = None
    summary: str | None = None
    background: str | None = None
    tags: list[str] = Field(default_factory=list)
    meta: Json = Field(default_factory=dict)
    date: DateLabel | None = None
    date_context: str | None = None
    source_text: str | None = None


class EntityUpdate(Scoped, Patch):
    name: Title | None = None
    entity_type: EntityType | None = None
    faction_id: str | None = None
    summary: str | None = None
    background: str | None = None
    tags: list[str] | None = None
    meta: Json | None = None
    date: DateLabel | None = None
    date_context: str | None = None
    source_text: str | None = None


class EntityResponse(EntityCreate, Stored):
    extracted_by_ai: bool


class RelationCreate(Scoped):
    source_id: str
    target_id: str
    relation_type: RelationType
    label: str | None = Field(None, max_length=255)
    date_start: DateLabel | None = None
    date_end: DateLabel | None = None
    meta: Json = Field(default_factory=dict)


class RelationUpdate(Scoped, Patch):
    source_id: str | None = None
    target_id: str | None = None
    relation_type: RelationType | None = None
    label: str | None = Field(None, max_length=255)
    date_start: DateLabel | None = None
    date_end: DateLabel | None = None
    meta: Json | None = None


class RelationResponse(RelationCreate, Stored):
    pass


class EventCreate(Scoped):
    title: Title
    description: str | None = None
    date: DateLabel
    date_context: str | None = None
    entity_ids: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    source_text: str | None = None


class EventUpdate(Scoped, Patch):
    title: Title | None = None
    description: str | None = None
    date: DateLabel | None = None
    date_context: str | None = None
    entity_ids: list[str] | None = None
    tags: list[str] | None = None
    source_text: str | None = None

    @field_validator("date")
    @classmethod
    def require_date(cls, value):
        if value is None:
            raise ValueError("时间表达不可为空")
        return value


class EventResponse(EventCreate, Stored):
    date_order: int
    extracted_by_ai: bool
    meta: Json = Field(default_factory=dict)


class ReviewDecision(ApiModel):
    action: Literal["confirm", "dismiss", "reopen"]
    anchor_id: str | None = None
    date: DateLabel | None = None
    revision: str


class LintIssueResponse(Stored):
    world_id: str | None = None
    severity: Literal["error", "warning", "info"]
    title: Title
    description: str | None = None
    entity1_id: str | None = None
    entity2_id: str | None = None
    entity1_name: str | None = None
    entity2_name: str | None = None
    issue_type: str | None = Field(None, max_length=50)
    source_lore_id: str | None = None
    resolved: bool
    meta: Json = Field(default_factory=dict)


class LintIssueUpdate(ApiModel):
    resolved: bool


class LintRunResponse(ApiModel):
    issues: list[LintIssueResponse]
    summary: dict[str, int]


class AiExtractRequest(Scoped):
    text: str = Field(..., min_length=1, max_length=250000, pattern=r"\S")
    types: list[ExtractType] = Field(
        default_factory=lambda: ["character", "faction", "item", "location", "event", "containment"],
        min_length=1,
    )
    provider: str | None = None


class AiExtractEntity(ApiModel):
    source_text: str | None = Field(None, max_length=500)
    character: dict[CharacterField, str] = Field(default_factory=dict)
    name: Title
    entity_type: ExtractType
    summary: str | None = None
    background: str | None = None
    date: DateLabel | None = None
    date_context: str | None = None
    faction: str | None = None
    tags: list[str] = Field(default_factory=list)
    relations: list[tuple[Title, RelationType, Title | None]] = Field(default_factory=list)


class AiExtractEvent(ApiModel):
    source_text: str | None = Field(None, max_length=500)
    title: Title
    description: str | None = None
    date: DateLabel = "unknown"
    date_context: str | None = None
    entities: list[Title] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)


class AiExtractResponse(ApiModel):
    entities: list[AiExtractEntity] = Field(default_factory=list)
    events: list[AiExtractEvent] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    source_document_id: str | None = None
    batch_id: str | None = None


class AiCommit(AiExtractRequest):
    world_id: str
    source_title: Title | None = None
    result: AiExtractResponse


class GraphNode(ApiModel):
    id: str
    name: str
    entity_type: str
    color: str | None = None
    size: int = 8
    faction: str | None = None
    summary: str | None = None
    tags: list[str] = Field(default_factory=list)
    url: str | None = None
    status: str | None = None
    canonical_name: str | None = None


class GraphLink(ApiModel):
    relation_id: str | None = None
    source: str
    target: str
    relation_type: str
    label: str | None = None
    color: str | None = None
    date_start: str | None = None
    date_end: str | None = None


class GraphResponse(ApiModel):
    nodes: list[GraphNode]
    links: list[GraphLink]


class DashboardStats(ApiModel):
    characters: int = 0
    factions: int = 0
    items: int = 0
    implied_memberships: int = 0
    relations: int = 0
    events: int = 0
    issues: int = 0


class DashboardWorldSummary(ApiModel):
    id: str
    name: str
    slug: str
    description: str | None = None
    source_url: str | None = None
    document_count: int = 0
    available_document_count: int = 0
    entity_count: int = 0
    event_count: int = 0
    dossier_id: str | None = None


class DashboardOverview(ApiModel):
    worlds: int = 0
    documents: int = 0
    available_documents: int = 0
    missing_documents: int = 0
    lore: int = 0
    relations: int = 0
    events: int = 0
    issues: int = 0
    world_summaries: list[DashboardWorldSummary] = Field(default_factory=list)
