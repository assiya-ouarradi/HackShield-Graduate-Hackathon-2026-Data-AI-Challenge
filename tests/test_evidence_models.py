import pytest
from pydantic import ValidationError

from src.evidence.models import EvidenceRecord, EvidenceStore
from src.evidence.validator import validate_evidence_store


def _store():
    return {
        "claim_id": "CLM-1",
        "domain": "auto",
        "evidences": [{
            "evidence_id": "ev-form-date",
            "source_type": "form",
            "source_ref": "claim.json#incident.date",
            "claim": "Incident date is 2026-11-17.",
            "confidence": 0.99,
            "attributes": {"incident_date": "2026-11-17"},
        }],
        "fraud": {"score": 0.1, "signals": []},
        "consistency": {"status": "consistent", "issues": []},
    }


def test_handwritten_valid_store_passes_real_schema():
    assert validate_evidence_store(_store()) == []


def test_confidence_outside_allowed_range_is_rejected():
    evidence = _store()["evidences"][0] | {"confidence": 1.1}
    with pytest.raises(ValidationError):
        EvidenceRecord(**evidence)


def test_missing_required_field_is_rejected():
    evidence = _store()["evidences"][0]
    del evidence["claim"]
    with pytest.raises(ValidationError):
        EvidenceRecord(**evidence)


def test_duplicate_ids_are_detected_by_model_and_schema_validator():
    store = _store()
    store["evidences"].append(store["evidences"][0].copy())
    assert any("unique" in error for error in validate_evidence_store(store))
    with pytest.raises(ValidationError, match="unique"):
        EvidenceStore(**store)


def test_pydantic_dump_validates_against_schema():
    store = EvidenceStore(**_store())
    assert validate_evidence_store(store.model_dump(mode="json")) == []
