"""Extract directly stated fields from a JSON claim form."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from src.extraction.models import ExtractorResult, Observation

FIELD_PATHS = (
    "claim_id",
    "domain",
    "declared_at",
    "incident.date",
    "incident.location",
    "incident.description",
    "incident.estimated_amount_eur",
    "policy.policy_id",
    "policy.coverage",
    "policy.deductible_eur",
)


def _record_parts(file_record: Any) -> tuple[Path, str]:
    path = Path(getattr(file_record, "path", file_record))
    name = getattr(file_record, "name", path.name)
    return path, name


def _value_at(payload: dict, dotted_path: str) -> Any:
    current: Any = payload
    for part in dotted_path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def extract_form(file_record: Any) -> ExtractorResult:
    """Read form fields with their JSON pointer-like paths as locators."""
    path, name = _record_parts(file_record)
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        return ExtractorResult(status="failed", error=f"Could not read claim form: {exc}")
    if not isinstance(payload, dict):
        return ExtractorResult(status="failed", error="Claim form JSON root must be an object")

    observations: list[Observation] = []
    missing: list[str] = []
    for field_path in FIELD_PATHS:
        value = _value_at(payload, field_path)
        if value is None or (isinstance(value, str) and not value.strip()):
            missing.append(field_path)
            continue
        attributes: dict[str, Any] = {"field": field_path, "value": value}
        if field_path == "incident.estimated_amount_eur":
            attributes["amount_eur"] = value
        observations.append(
            Observation(
                claim=f"The claim form states {field_path} = {value!s}.",
                attributes=attributes,
                source_file=name,
                source_type="form",
                locator=field_path,
                confidence=0.99,
            )
        )
    return ExtractorResult(
        status="partial" if missing else "ok",
        observations=observations,
        error=f"Missing form fields: {', '.join(missing)}" if missing else None,
    )
