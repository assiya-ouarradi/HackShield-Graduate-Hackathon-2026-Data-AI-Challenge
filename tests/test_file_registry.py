import json

import pytest
from PIL import Image

from src.intake.file_registry import build_registry


def _write_jpg(path):
    Image.new("RGB", (20, 20), "white").save(path, format="JPEG")


def test_registry_classifies_known_files_case_insensitively(tmp_path):
    (tmp_path / "claim.JSON").write_text(json.dumps({"claim_id": "CLM-1", "incident": {}}), encoding="utf-8")
    _write_jpg(tmp_path / "photo.JPG")
    (tmp_path / "estimate.txt").write_text("estimate", encoding="utf-8")
    (tmp_path / "scan.pdf").write_bytes(b"%PDF-1.4\n")

    registry = build_registry(tmp_path)
    kinds = {record.name: record.kind for record in registry.files}
    assert kinds == {"claim.JSON": "json_form", "estimate.txt": "text", "photo.JPG": "image", "scan.pdf": "pdf"}
    assert next(record for record in registry.files if record.name == "photo.JPG").extension == ".jpg"


def test_registry_lists_empty_file_and_unknown_extension(tmp_path):
    (tmp_path / "empty.txt").touch()
    (tmp_path / "payload.bin").write_bytes(b"x")

    registry = build_registry(tmp_path)
    by_name = {record.name: record for record in registry.files}
    assert by_name["empty.txt"].size_bytes == 0
    assert by_name["payload.bin"].kind == "unknown"


def test_registry_ignores_subfolders_and_uses_claim_id_from_form(tmp_path):
    (tmp_path / "claim.json").write_text(json.dumps({"claim_id": "CLM-REAL", "incident": {}}), encoding="utf-8")
    nested = tmp_path / "nested"
    nested.mkdir()
    (nested / "hidden.jpg").touch()

    registry = build_registry(tmp_path)
    assert registry.claim_id == "CLM-REAL"
    assert [record.name for record in registry.files] == ["claim.json"]


def test_registry_falls_back_to_folder_name(tmp_path):
    (tmp_path / "claim.json").write_text("not json", encoding="utf-8")
    assert build_registry(tmp_path).claim_id == tmp_path.name


def test_registry_missing_directory_raises(tmp_path):
    with pytest.raises(NotADirectoryError):
        build_registry(tmp_path / "absent")
