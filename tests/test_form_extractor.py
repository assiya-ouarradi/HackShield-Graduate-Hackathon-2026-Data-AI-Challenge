import json

from src.extraction.form_extractor import extract_form


def _claim():
    return {
        "claim_id": "CLM-1",
        "domain": "auto",
        "declared_at": "2026-11-18T09:30:00Z",
        "incident": {"date": "2026-11-17", "location": "Parking", "description": "Side impact", "estimated_amount_eur": 1850},
        "policy": {"policy_id": "POL-1", "coverage": "collision", "deductible_eur": 300},
    }


def test_sample_form_extracts_expected_fields_with_source_and_locator(tmp_path):
    path = tmp_path / "claim.json"
    path.write_text(json.dumps(_claim()), encoding="utf-8")
    result = extract_form(path)
    assert result.status == "ok"
    assert len(result.observations) == 10
    date = next(item for item in result.observations if item.locator == "incident.date")
    assert date.attributes["value"] == "2026-11-17"
    assert date.source_file == "claim.json"
    assert date.source_type == "form"


def test_missing_field_is_skipped_and_makes_result_partial(tmp_path):
    claim = _claim()
    del claim["incident"]["location"]
    path = tmp_path / "claim.json"
    path.write_text(json.dumps(claim), encoding="utf-8")
    result = extract_form(path)
    assert result.status == "partial"
    assert "incident.location" in result.error
    assert all(item.locator != "incident.location" for item in result.observations)


def test_broken_json_returns_failed_without_raising(tmp_path):
    path = tmp_path / "claim.json"
    path.write_text("{broken", encoding="utf-8")
    result = extract_form(path)
    assert result.status == "failed"
    assert result.error
