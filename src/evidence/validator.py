"""Validate EvidenceStore data against the repository's JSON Schema."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from src.config import PROJECT_ROOT
from src.evidence.models import EvidenceStore

SCHEMA_PATH = PROJECT_ROOT / "contracts" / "evidence-store.schema.json"


@lru_cache(maxsize=1)
def _schema() -> dict[str, Any]:
    with SCHEMA_PATH.open(encoding="utf-8") as handle:
        schema = json.load(handle)
    Draft202012Validator.check_schema(schema)
    return schema


def validate_evidence_store(store: EvidenceStore | dict[str, Any]) -> list[str]:
    """Return human-readable schema errors; an empty list means valid."""
    payload = store.model_dump(mode="json") if isinstance(store, EvidenceStore) else store
    errors = [
        f"{'.'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
        for error in Draft202012Validator(_schema()).iter_errors(payload)
    ]
    evidences = payload.get("evidences", []) if isinstance(payload, dict) else []
    if isinstance(evidences, list):
        ids = [row.get("evidence_id") for row in evidences if isinstance(row, dict)]
        if len(ids) != len(set(ids)):
            errors.append("evidences: evidence_id values must be unique")
    return sorted(errors)
