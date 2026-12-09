"""Small, offline-friendly configuration surface for the Part 1 pipeline."""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024
MIN_IMAGE_WIDTH = 64
MIN_IMAGE_HEIGHT = 64

SUPPORTED_EXTENSIONS = {
    ".json": "json_form",
    ".pdf": "pdf",
    ".txt": "text",
    ".png": "image",
    ".jpg": "image",
    ".jpeg": "image",
    ".gif": "image",
    ".webp": "image",
    ".bmp": "image",
    ".tif": "image",
    ".tiff": "image",
    ".svg": "image",
}


def _read_local_env() -> dict[str, str]:
    """Read simple KEY=VALUE entries without requiring python-dotenv."""
    env_path = PROJECT_ROOT / ".env"
    values: dict[str, str] = {}
    try:
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip("\"'")
    except OSError:
        pass
    return values


def setting(name: str, default: str = "") -> str:
    """Environment variables take precedence over the local .env file."""
    return os.environ.get(name, _read_local_env().get(name, default))


def yolo_settings() -> tuple[str, str]:
    """Return configured YOLO model name and local weights path.

    Weights are only loaded from a local path. The pipeline never downloads a
    model implicitly, which keeps runs deterministic and offline.
    """
    model_name = setting("VERICLAIM_YOLO_MODEL", "vehicle-damage-yolo")
    raw_weights = setting("VERICLAIM_YOLO_WEIGHTS", "")
    weights = str((PROJECT_ROOT / raw_weights).resolve()) if raw_weights else ""
    return model_name, weights
