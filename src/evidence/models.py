"""Pydantic models that mirror contracts/evidence-store.schema.json."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

SourceType = Literal["form", "image", "pdf", "audio", "contract"]
ConsistencyStatus = Literal["consistent", "ambiguous", "inconsistent"]


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str = Field(pattern=r"^ev-[a-z0-9-]+$")
    source_type: SourceType
    source_ref: str
    claim: str
    confidence: float = Field(ge=0, le=1)
    attributes: dict = Field(default_factory=dict)


class FraudInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    score: float = Field(ge=0, le=1)
    signals: list[str]


class ConsistencyInfo(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: ConsistencyStatus
    issues: list[str]


class EvidenceStore(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    domain: Literal["auto"] = "auto"
    evidences: list[EvidenceRecord]
    fraud: FraudInfo
    consistency: ConsistencyInfo

    @model_validator(mode="after")
    def evidence_ids_are_unique(self) -> "EvidenceStore":
        ids = [item.evidence_id for item in self.evidences]
        if len(ids) != len(set(ids)):
            raise ValueError("evidence_id values must be unique")
        return self
