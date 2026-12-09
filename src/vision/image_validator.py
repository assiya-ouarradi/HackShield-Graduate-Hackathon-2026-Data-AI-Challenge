"""Validate raster and SVG image files without letting bad files crash intake."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path

from pydantic import BaseModel, ConfigDict

from src.config import MIN_IMAGE_HEIGHT, MIN_IMAGE_WIDTH


class ImageValidation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid: bool
    reason: str
    width: int | None = None
    height: int | None = None
    format: str | None = None


def _dimension(value: str | None, name: str) -> int:
    if not value:
        raise ValueError(f"SVG {name} is missing")
    match = re.match(r"^\s*(\d+(?:\.\d+)?)", value)
    if not match:
        raise ValueError(f"SVG {name} is not numeric")
    result = int(float(match.group(1)))
    if result <= 0:
        raise ValueError(f"SVG {name} must be positive")
    return result


def validate_image(path: str | Path) -> ImageValidation:
    """Check dimensions and decodability for raster images or SVG vectors."""
    image_path = Path(path)
    try:
        if image_path.stat().st_size == 0:
            return ImageValidation(valid=False, reason="Image file is empty")
        if image_path.suffix.lower() == ".svg":
            root = ET.parse(image_path).getroot()
            if root.tag.rsplit("}", 1)[-1].lower() != "svg":
                return ImageValidation(valid=False, reason="Document root is not SVG")
            width = _dimension(root.get("width"), "width")
            height = _dimension(root.get("height"), "height")
            if width < MIN_IMAGE_WIDTH or height < MIN_IMAGE_HEIGHT:
                return ImageValidation(
                    valid=False,
                    reason=f"Image is below minimum size {MIN_IMAGE_WIDTH}x{MIN_IMAGE_HEIGHT}",
                    width=width,
                    height=height,
                    format="SVG",
                )
            return ImageValidation(valid=True, reason="SVG is well-formed and meets minimum dimensions", width=width, height=height, format="SVG")

        from PIL import Image

        with Image.open(image_path) as image:
            image.verify()
        with Image.open(image_path) as image:
            width, height, image_format = image.width, image.height, image.format
        if width < MIN_IMAGE_WIDTH or height < MIN_IMAGE_HEIGHT:
            return ImageValidation(
                valid=False,
                reason=f"Image is below minimum size {MIN_IMAGE_WIDTH}x{MIN_IMAGE_HEIGHT}",
                width=width,
                height=height,
                format=image_format,
            )
        return ImageValidation(valid=True, reason="Image decoded and meets minimum dimensions", width=width, height=height, format=image_format)
    except Exception as exc:  # Includes Pillow and XML format-specific exceptions.
        return ImageValidation(valid=False, reason=f"Image could not be read: {exc}")
