"""Versioned archive contract. v1 is the unversioned export from Nexus-Lore 0.2."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas import (
    DateLabel,
    EntityCreate,
    EventCreate,
    Json,
    LintIssueResponse,
    RelationCreate,
    SourceDocumentCreate,
    WorldCreate,
)


class Archived(BaseModel):
    id: str = Field(min_length=1, max_length=120)
    created_at: datetime | None = None
    updated_at: datetime | None = None


class ArchivedWorld(WorldCreate, Archived):
    pass


class ArchivedSource(SourceDocumentCreate, Archived):
    pass


class ArchivedEntity(EntityCreate, Archived):
    extracted_by_ai: bool = False


class ArchivedRelation(RelationCreate, Archived):
    pass


class ArchivedReview(BaseModel):
    status: Literal["confirmed", "dismissed"]
    original_date: DateLabel
    original_order: int = Field(ge=-2147483648, le=2147483647, strict=True)
    anchor_id: str | None = None
    anchor_date: DateLabel | None = None
    manual: bool = False


class ArchivedEvent(EventCreate, Archived):
    meta: Json = Field(default_factory=dict)
    date_order: int = Field(default=0, ge=-2147483648, le=2147483647)
    extracted_by_ai: bool = False

    @field_validator("meta")
    @classmethod
    def check_review(cls, meta):
        if "time_review" in meta:
            ArchivedReview.model_validate(meta["time_review"])
        return meta


class Archive(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal[1, 2] = 1
    worlds: list[ArchivedWorld] = Field(min_length=1)
    documents: list[ArchivedSource] = Field(default_factory=list)
    entities: list[ArchivedEntity] = Field(default_factory=list)
    relations: list[ArchivedRelation] = Field(default_factory=list)
    events: list[ArchivedEvent] = Field(default_factory=list)
    issues: list[LintIssueResponse] = Field(default_factory=list)


class ImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    world_id: str
    source_world_id: str | None = None
    strategy: Literal["skip", "merge", "overwrite"] = "skip"
    include_world: bool = False
    archive: Archive


class CommitImport(ImportRequest):
    token: str = Field(min_length=64, max_length=64)
