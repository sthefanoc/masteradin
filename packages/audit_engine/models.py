"""Public report shapes. No response bodies, selectors supplied by a page or traces."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

Status = Literal["pass", "warning", "fail", "unknown", "irrelevant", "info"]


class Finding(BaseModel):
    rule: str
    version: int
    category: str
    status: Status
    severity: Literal["high", "medium", "low", "info"]
    weight: int
    effort: Literal["low", "medium", "high"]
    blocking: bool
    confidence: Literal["observed", "review"]
    remediation: str
    source: str
    evidenceIndex: int


class Device(BaseModel):
    device: Literal["mobile", "desktop"]
    width: int
    height: int
    observedAt: datetime
    textChanged: bool | None
    overflow: bool
    controls: bool
    focus: bool
    violations: list[str] | None
    incomplete: int | None


class Lab(BaseModel):
    device: str
    scope: str
    version: str
    observedAt: datetime
    omitted: int
    fcpMs: float | None = Field(ge=0, allow_inf_nan=False)
    lcpMs: float | None = Field(ge=0, allow_inf_nan=False)
    cls: float | None = Field(ge=0, allow_inf_nan=False)


class Analysis(BaseModel):
    version: int
    findings: list[Finding]
    redirects: list[int]
    crawlers: dict[str, str]
    devices: list[Device]
    lab: Lab | None
    gaps: list[str]
    omitted: int


class Score(BaseModel):
    category: str
    evaluated: int
    applicable: int
    coverage: int | None
    score: int | None
