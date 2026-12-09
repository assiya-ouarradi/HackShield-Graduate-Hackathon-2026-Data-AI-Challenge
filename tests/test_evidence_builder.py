import json
import shutil
from pathlib import Path

from src.evidence.evidence_builder import build_evidence_store
from src.evidence.validator import validate_evidence_store
from src.extraction.models import ExtractorResult
from src.intake.validation import validate_claim
from src.orchestrator import run_extractors


SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample-claim"


def _copy_sample(target: Path, omit: str | None = None):
    shutil.copytree(SAMPLE, target, ignore=shutil.ignore_patterns(omit) if omit else None)


def test_sample_results_build_schema_valid_store_with_unique_stable_ids(tmp_path):
    claim_dir = tmp_path / "sample"
    _copy_sample(claim_dir)
    intake = validate_claim(claim_dir)
    results = run_extractors(intake)
    first = build_evidence_store(intake, results)
    second = build_evidence_store(intake, results)
    assert validate_evidence_store(first) == []
    ids = [evidence.evidence_id for evidence in first.evidences]
    assert len(ids) == len(set(ids))
    assert ids == [evidence.evidence_id for evidence in second.evidences]
    assert all(evidence.source_type and evidence.source_ref for evidence in first.evidences)


def test_failed_image_extraction_is_preserved_as_evidence():
    intake = validate_claim(SAMPLE)
    result = ExtractorResult(status="failed", source_file="bad.jpg", source_type="image", error="test failure")
    store = build_evidence_store(intake, [result])
    evidence = next(item for item in store.evidences if item.attributes.get("status") == "failed")
    assert evidence.source_type == "image"
    assert "test failure" in evidence.claim


def test_missing_required_files_are_preserved(tmp_path):
    claim_dir = tmp_path / "missing"
    _copy_sample(claim_dir, omit="damage-front-bumper.svg")
    intake = validate_claim(claim_dir)
    store = build_evidence_store(intake, [])
    missing = [item for item in store.evidences if item.attributes.get("status") == "missing"]
    assert any("damage-front-bumper.svg" in item.claim for item in missing)


def test_extractor_results_are_not_required_for_intake_failures(tmp_path):
    claim_dir = tmp_path / "one-file"
    claim_dir.mkdir()
    payload = {
        "claim_id": "CLM-MISSING",
        "incident": {"date": "2026-01-01", "location": "X", "description": "Y", "estimated_amount_eur": 10},
        "policy": {"policy_id": "P", "coverage": "collision", "deductible_eur": 0},
        "attachments": [{"type": "image", "path": "missing.jpg"}],
    }
    (claim_dir / "claim.json").write_text(json.dumps(payload), encoding="utf-8")
    intake = validate_claim(claim_dir)
    assert any("missing.jpg" in item for item in intake.missing)
    store = build_evidence_store(intake, [])
    assert any(item.attributes.get("missing") == "attachment:missing.jpg" for item in store.evidences)
