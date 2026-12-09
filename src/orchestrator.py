"""Deterministic routing from intake file kind to the Part 1 extractors."""

from __future__ import annotations

from collections.abc import Callable

from src.extraction.document_extractor import extract_document
from src.extraction.form_extractor import extract_form
from src.extraction.models import ExtractorResult, Observation
from src.intake.validation import IntakeFile, IntakeResult
from src.vision.damage_detector import detect_damage
from src.vision.image_validator import validate_image

Extractor = Callable[[IntakeFile], ExtractorResult]
ROUTING_TABLE: dict[str, Extractor] = {
    "json_form": extract_form,
    "text": extract_document,
    "pdf": extract_document,
    "image": detect_damage,  # Called only after validate_image succeeds below.
}


def _with_source(result: ExtractorResult, file: IntakeFile, source_type: str) -> ExtractorResult:
    return result.model_copy(update={"source_file": file.name, "source_type": source_type})


def run_extractors(intake: IntakeResult) -> list[ExtractorResult]:
    """Run valid inputs in deterministic order; record each exception as a result."""
    results: list[ExtractorResult] = []
    for file in intake.files:
        if file.status == "invalid" or not file.processable:
            continue
        if file.kind == "image":
            try:
                image_check = validate_image(file.path)
            except Exception as exc:
                image_check = None
                results.append(
                    ExtractorResult(status="failed", error=f"Image validation raised: {exc}", source_file=file.name, source_type="image")
                )
            if image_check is None:
                continue
            if not image_check.valid:
                results.append(
                    ExtractorResult(
                        status="failed",
                        error=f"Image validation failed: {image_check.reason}",
                        source_file=file.name,
                        source_type="image",
                    )
                )
                continue
            results.append(
                ExtractorResult(
                    status="ok",
                    source_file=file.name,
                    source_type="image",
                    observations=[
                        Observation(
                            claim=f"{file.name} passed image validation ({image_check.format}, {image_check.width}x{image_check.height}).",
                            attributes={"valid": True, "format": image_check.format, "width": image_check.width, "height": image_check.height},
                            source_file=file.name,
                            source_type="image",
                            locator="image-metadata",
                            confidence=0.99,
                        )
                    ],
                )
            )
            try:
                results.append(_with_source(ROUTING_TABLE["image"](file), file, "image"))
            except Exception as exc:
                results.append(
                    ExtractorResult(status="failed", error=f"Damage detector raised: {exc}", source_file=file.name, source_type="image")
                )
            continue

        extractor = ROUTING_TABLE.get(file.kind)
        if extractor is None:
            results.append(
                ExtractorResult(
                    status="failed",
                    error=f"No extractor is configured for file kind '{file.kind}'",
                    source_file=file.name,
                    source_type="form",
                )
            )
            continue
        source_type = "form" if file.kind == "json_form" else "pdf"
        try:
            results.append(_with_source(extractor(file), file, source_type))
        except Exception as exc:
            results.append(
                ExtractorResult(
                    status="failed",
                    error=f"{file.kind} extractor raised: {exc}",
                    source_file=file.name,
                    source_type=source_type,
                )
            )
    return results
