from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from packages.audit_engine.models import Analysis, Score


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    url: str = Field(min_length=1, max_length=2048)
    locale: Literal["en", "pt-BR"]
    maxPages: int = Field(default=5, ge=1, le=5)


class Accepted(BaseModel):
    id: UUID
    statusUrl: str


class Progress(BaseModel):
    state: Literal["queued", "running", "complete", "partial", "failed"]
    completed: int
    limit: int
    skips: dict[str, int]
    reason: str | None
    nextPollMs: int | None


class Evidence(BaseModel):
    selector: str
    excerpt: str
    textHash: str


class Page(BaseModel):
    id: UUID
    url: str
    status: int | None
    skip: str | None
    observedAt: datetime
    evidence: list[Evidence]
    analysis: Analysis | None


class Report(BaseModel):
    version: int
    url: str
    locale: Literal["en", "pt-BR"]
    createdAt: datetime
    expiresAt: datetime
    progress: Progress
    pages: list[Page]
    scores: list[Score]
