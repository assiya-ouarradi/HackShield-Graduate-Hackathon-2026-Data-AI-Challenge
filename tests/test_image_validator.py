from pathlib import Path

from PIL import Image

from src.vision.image_validator import validate_image


def test_valid_generated_raster_image(tmp_path):
    path = tmp_path / "photo.png"
    Image.new("RGB", (100, 100), "white").save(path)
    assert validate_image(path).valid


def test_random_bytes_named_jpg_are_invalid(tmp_path):
    path = tmp_path / "bad.jpg"
    path.write_bytes(b"not a jpeg")
    assert not validate_image(path).valid


def test_empty_image_is_invalid(tmp_path):
    path = tmp_path / "empty.png"
    path.touch()
    assert not validate_image(path).valid


def test_tiny_image_is_invalid(tmp_path):
    path = tmp_path / "tiny.png"
    Image.new("RGB", (10, 10), "white").save(path)
    result = validate_image(path)
    assert not result.valid
    assert result.width == 10


def test_sample_svg_image_is_valid():
    sample = Path(__file__).resolve().parents[1] / "data" / "sample-claim" / "damage-left-side.svg"
    result = validate_image(sample)
    assert result.valid
    assert (result.width, result.height, result.format) == (1200, 700, "SVG")
