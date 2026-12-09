import json

from PIL import Image

from src.intake.validation import validate_claim


def _claim():
    return {
        "claim_id": "CLM-TEST-001",
        "incident": {
            "date": "2026-11-17",
            "location": "Parking",
            "description": "Lateral collision",
            "estimated_amount_eur": 500,
        },
        "policy": {"policy_id": "POL-1", "coverage": "collision", "deductible_eur": 100},
    }


def _write_valid_dossier(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "claim.json").write_text(json.dumps(_claim()), encoding="utf-8")
    Image.new("RGB", (100, 100), "white").save(directory / "photo.jpg", format="JPEG")


def test_valid_dossier_can_proceed(tmp_path):
    _write_valid_dossier(tmp_path)
    result = validate_claim(tmp_path)
    assert result.can_proceed is True
    assert result.claim_id == "CLM-TEST-001"
    assert not result.missing
    assert not result.incomplete


def test_missing_required_modality_is_listed(tmp_path):
    (tmp_path / "claim.json").write_text(json.dumps(_claim()), encoding="utf-8")
    result = validate_claim(tmp_path)
    assert not result.can_proceed
    assert any("additional modality" in item for item in result.missing)


def test_unsupported_extension_is_invalid(tmp_path):
    _write_valid_dossier(tmp_path)
    (tmp_path / "payload.exe").write_bytes(b"MZ\x00\x00")
    result = validate_claim(tmp_path)
    invalid = next(item for item in result.files if item.name == "payload.exe")
    assert invalid.status == "invalid"
    assert "Unsupported" in invalid.reason


def test_corrupted_json_is_invalid(tmp_path):
    _write_valid_dossier(tmp_path)
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    result = validate_claim(tmp_path)
    invalid = next(item for item in result.files if item.name == "broken.json")
    assert invalid.status == "invalid"
    assert "JSON" in invalid.reason


def test_random_bytes_named_jpg_are_invalid(tmp_path):
    _write_valid_dossier(tmp_path)
    (tmp_path / "broken.jpg").write_bytes(b"these are not image bytes")
    result = validate_claim(tmp_path)
    invalid = next(item for item in result.files if item.name == "broken.jpg")
    assert invalid.status == "invalid"
    assert "does not match" in invalid.reason


def test_empty_file_is_invalid(tmp_path):
    _write_valid_dossier(tmp_path)
    (tmp_path / "empty.txt").touch()
    result = validate_claim(tmp_path)
    invalid = next(item for item in result.files if item.name == "empty.txt")
    assert invalid.status == "invalid"
    assert invalid.reason == "File is empty"


def test_missing_required_form_field_is_incomplete(tmp_path):
    _write_valid_dossier(tmp_path)
    claim = _claim()
    del claim["incident"]["date"]
    (tmp_path / "claim.json").write_text(json.dumps(claim), encoding="utf-8")
    result = validate_claim(tmp_path)
    assert any(item.field == "incident.date" for item in result.incomplete)
    assert not result.can_proceed


def test_content_with_wrong_extension_is_invalid(tmp_path):
    _write_valid_dossier(tmp_path)
    Image.new("RGB", (100, 100), "white").save(tmp_path / "wrong.txt", format="PNG")
    result = validate_claim(tmp_path)
    invalid = next(item for item in result.files if item.name == "wrong.txt")
    assert invalid.status == "invalid"
    assert "control characters" in invalid.reason or "UTF-8" in invalid.reason


def test_sample_claim_folder_validates(tmp_path):
    sample = __import__("pathlib").Path(__file__).resolve().parents[1] / "data" / "sample-claim"
    result = validate_claim(sample)
    assert result.can_proceed is True
    assert result.claim_id == "CLM-DEMO-001"
