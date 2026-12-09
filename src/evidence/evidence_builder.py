"""Convert intake and extractor results into the contracted EvidenceStore."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

from src.evidence.models import ConsistencyInfo, EvidenceRecord, EvidenceStore, FraudInfo, SourceType
from src.evidence.validator import validate_evidence_store
from src.extraction.models import ExtractorResult, Observation
from src.intake.validation import IntakeResult


def _slug(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")
    return slug or "item"


def _source_type_for_kind(kind: str) -> SourceType:
    if kind == "image":
        return "image"
    if kind in {"text", "pdf"}:
        return "pdf"
    if kind == "unknown":
        return "pdf"  # Closest document-like source type permitted by the schema.
    return "form"


def _source_type_for_missing(label: str) -> SourceType:
    lower = label.lower()
    if "image" in lower:
        return "image"
    if "pdf" in lower or "text" in lower or "estimate" in lower:
        return "pdf"
    return "form"


def _make_record(
    *,
    source_type: SourceType,
    source_file: str,
    locator: str,
    claim: str,
    confidence: float,
    attributes: dict,
    used_ids: set[str],
) -> EvidenceRecord:
    base = f"ev-{source_type}-{_slug(locator)}"
    evidence_id = base
    if evidence_id in used_ids:
        evidence_id = f"{base}-{_slug(Path(source_file).stem)}"
    counter = 2
    while evidence_id in used_ids:
        evidence_id = f"{base}-{_slug(Path(source_file).stem)}-{counter}"
        counter += 1
    used_ids.add(evidence_id)
    return EvidenceRecord(
        evidence_id=evidence_id,
        source_type=source_type,
        source_ref=f"{source_file}#{locator}",
        claim=claim,
        confidence=confidence,
        attributes=attributes,
    )


def build_evidence_store(intake: IntakeResult, results: Iterable[ExtractorResult]) -> EvidenceStore:
    """Build deterministic evidence and explicitly preserve intake/extraction failures."""
    evidences: list[EvidenceRecord] = []
    used_ids: set[str] = set()
    issues: list[str] = []

    def add(**record: object) -> None:
        evidences.append(_make_record(**record, used_ids=used_ids))  # type: ignore[arg-type]

    for file in intake.files:
        if file.status == "invalid":
            source_type = _source_type_for_kind(file.kind)
            message = f"Input file {file.name} is invalid: {file.reason}"
            issues.append(message)
            add(
                source_type=source_type,
                source_file=file.name,
                locator="intake-status",
                claim=message,
                confidence=0.0,
                attributes={"status": "invalid", "kind": file.kind, "reason": file.reason},
            )
        elif not file.processable:
            add(
                source_type="form",
                source_file=file.name,
                locator="intake-status",
                claim=f"{file.name} was recognized as a reference JSON file and was not extracted as a claim form.",
                confidence=0.0,
                attributes={"status": "ignored_reference", "reason": file.reason},
            )

    for item in intake.incomplete:
        message = f"Required form field {item.field} is missing from {item.file}."
        issues.append(message)
        add(
            source_type="form",
            source_file=item.file,
            locator=item.field,
            claim=message,
            confidence=0.0,
            attributes={"status": "incomplete", "field": item.field},
        )

    for missing in intake.missing:
        message = f"Required input is missing: {missing}."
        issues.append(message)
        source_file = "intake"
        add(
            source_type=_source_type_for_missing(missing),
            source_file=source_file,
            locator=f"missing-{missing}",
            claim=message,
            confidence=0.0,
            attributes={"status": "missing", "missing": missing},
        )

    for result in results:
        source_file = result.source_file or (result.observations[0].source_file if result.observations else "unknown")
        source_type = result.source_type or (result.observations[0].source_type if result.observations else "form")
        for observation in result.observations:
            add(
                source_type=observation.source_type,
                source_file=observation.source_file,
                locator=observation.locator,
                claim=observation.claim,
                confidence=observation.confidence,
                attributes=observation.attributes,
            )

        if result.status != "ok" or result.error or not result.observations:
            message = result.error or f"{source_type} extraction completed without observations."
            if result.status in {"partial", "failed"} or not result.observations:
                issues.append(f"{source_file}: {message}")
            add(
                source_type=source_type,
                source_file=source_file,
                locator=f"extraction-{result.status}",
                claim=f"{source_type} extraction for {source_file}: {message}",
                confidence=0.0,
                attributes={"status": result.status, "error": result.error},
            )

    store = EvidenceStore(
        claim_id=intake.claim_id,
        domain="auto",
        evidences=evidences,
        fraud=FraudInfo(score=0.0, signals=["Not assessed in Part 1; score is a schema placeholder."]),
        consistency=ConsistencyInfo(
            status="ambiguous",
            issues=issues + ["Consistency analysis is out of scope for Part 1 and was not run."],
        ),
    )
    errors = validate_evidence_store(store)
    if errors:
        raise ValueError("EvidenceStore failed schema validation:\n- " + "\n- ".join(errors))
    return store
