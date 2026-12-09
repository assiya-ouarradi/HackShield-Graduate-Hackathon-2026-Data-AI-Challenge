from pathlib import Path

from PIL import Image

from src.vision import damage_detector


def test_sample_image_returns_extractor_result_structure():
    sample = Path(__file__).resolve().parents[1] / "data" / "sample-claim" / "damage-left-side.svg"
    result = damage_detector.detect_damage(sample)
    assert result.status in {"ok", "partial", "failed"}
    assert isinstance(result.observations, list)
    if result.status == "partial":
        assert result.error


def test_svg_red_mark_is_reported_as_unconfirmed_candidate(monkeypatch):
    sample = Path(__file__).resolve().parents[1] / "data" / "sample-claim" / "damage-left-side.svg"
    monkeypatch.setattr(damage_detector, "_load_model", lambda: (None, "no weights"))
    result = damage_detector.detect_damage(sample)
    assert result.status == "partial"
    assert len(result.observations) == 1
    observation = result.observations[0]
    assert observation.attributes["damage_type"] == "synthetic_marked_region"
    assert observation.attributes["box"] == [465.0, 280.0, 620.0, 395.0]
    assert observation.confidence == 0.6
    assert "not a trained damage classification" in observation.claim


def test_svg_without_red_mark_does_not_claim_no_damage(monkeypatch):
    sample = Path(__file__).resolve().parents[1] / "data" / "sample-claim" / "damage-front-bumper.svg"
    monkeypatch.setattr(damage_detector, "_load_model", lambda: (None, "no weights"))
    result = damage_detector.detect_damage(sample)
    assert result.status == "partial"
    assert result.observations == []
    assert "not evidence of no damage" in result.error


def test_invalid_image_returns_failed(tmp_path):
    path = tmp_path / "broken.jpg"
    path.write_bytes(b"not an image")
    assert damage_detector.detect_damage(path).status == "failed"


def test_blank_image_with_stub_model_has_no_invented_detections(tmp_path, monkeypatch):
    path = tmp_path / "blank.png"
    Image.new("RGB", (200, 200), "white").save(path)

    class EmptyBoxes:
        xyxy, conf, cls = [], [], []

    class Result:
        boxes = EmptyBoxes()

    class StubModel:
        names = {0: "dent"}

        def predict(self, **kwargs):
            return [Result()]

    monkeypatch.setattr(damage_detector, "_load_model", lambda: (StubModel(), None))
    result = damage_detector.detect_damage(path)
    assert result.status == "ok"
    assert result.observations == []
    assert "no damage detections" in result.error


def test_damage_observations_carry_box_source_and_confidence(tmp_path, monkeypatch):
    path = tmp_path / "photo.png"
    Image.new("RGB", (200, 200), "white").save(path)

    class Boxes:
        xyxy, conf, cls = [[1, 2, 30, 40]], [0.8], [0]

    class Result:
        boxes = Boxes()

    class StubModel:
        names = {0: "dent"}

        def predict(self, **kwargs):
            return [Result()]

    monkeypatch.setattr(damage_detector, "_load_model", lambda: (StubModel(), None))
    observation = damage_detector.detect_damage(path).observations[0]
    assert observation.source_file == "photo.png"
    assert observation.locator.startswith("bbox:")
    assert observation.attributes["box"] == [1.0, 2.0, 30.0, 40.0]
    assert 0 <= observation.confidence <= 1
