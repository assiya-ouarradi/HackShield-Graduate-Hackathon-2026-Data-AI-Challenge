import json
import shutil
from pathlib import Path

from src.evidence.validator import validate_evidence_store
from src.pipeline import run_pipeline, run_synthetic_dataset

SAMPLE = Path(__file__).resolve().parents[1] / "data" / "sample-claim"
DATASET = Path(__file__).resolve().parents[1] / "data" / "synthetic-dataset"


def _copy_sample(target: Path, omit: str | None = None):
    shutil.copytree(SAMPLE, target, ignore=shutil.ignore_patterns(omit) if omit else None)


def test_sample_pipeline_returns_valid_store_with_multiple_modalities():
    store = run_pipeline(SAMPLE)
    assert validate_evidence_store(store) == []
    assert store.claim_id == "CLM-DEMO-001"
    assert {item.source_type for item in store.evidences} >= {"form", "image", "pdf"}


def test_crashing_extractor_is_recorded_and_pipeline_continues(tmp_path, monkeypatch):
    import src.orchestrator as orchestrator

    claim_dir = tmp_path / "sample"
    _copy_sample(claim_dir)

    def crash(_file):
        raise RuntimeError("mocked extractor crash")

    monkeypatch.setitem(orchestrator.ROUTING_TABLE, "json_form", crash)
    store = run_pipeline(claim_dir)
    assert validate_evidence_store(store) == []
    assert any("mocked extractor crash" in item.claim for item in store.evidences)
    assert any(item.source_type == "pdf" and item.attributes.get("field") == "stated_total" for item in store.evidences)


def test_removed_declared_attachment_is_reported(tmp_path):
    claim_dir = tmp_path / "sample"
    _copy_sample(claim_dir, omit="damage-front-bumper.svg")
    store = run_pipeline(claim_dir)
    assert any(
        item.attributes.get("missing") == "attachment:damage-front-bumper.svg"
        for item in store.evidences
    )


def test_corrupted_image_is_visible_and_other_modalities_continue(tmp_path):
    claim_dir = tmp_path / "sample"
    _copy_sample(claim_dir)
    (claim_dir / "damage-left-side.svg").write_bytes(b"not an svg")
    store = run_pipeline(claim_dir)
    assert any(item.attributes.get("status") == "invalid" and item.source_type == "image" for item in store.evidences)
    assert any(item.source_type == "form" and item.attributes.get("field") == "incident.date" for item in store.evidences)
    assert any(item.source_type == "pdf" and item.attributes.get("field") == "stated_total" for item in store.evidences)


def test_each_synthetic_claim_runs_and_validates(tmp_path):
    stores = run_synthetic_dataset(DATASET)
    assert [store.claim_id for store in stores] == [
        "CLM-SYN-001", "CLM-SYN-002", "CLM-SYN-003", "CLM-SYN-004"
    ]
    assert all(validate_evidence_store(store) == [] for store in stores)
    assert all(store.evidences for store in stores)


def test_missing_claim_folder_becomes_a_valid_failure_store(tmp_path):
    store = run_pipeline(tmp_path / "not-here")
    assert validate_evidence_store(store) == []
    assert any(item.attributes.get("status") == "missing" for item in store.evidences)
