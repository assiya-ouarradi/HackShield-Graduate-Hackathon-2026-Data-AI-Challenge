"""Shared extraction result and observation types."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from src.evidence.models import SourceType


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim: str
    attributes: dict = Field(default_factory=dict)
    source_file: str
    source_type: SourceType
    locator: str
    confidence: float = Field(ge=0, le=1)


class ExtractorResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "partial", "failed"]
    observations: list[Observation] = Field(default_factory=list)
    error: str | None = None
    source_file: str | None = None
    source_type: SourceType | None = None
