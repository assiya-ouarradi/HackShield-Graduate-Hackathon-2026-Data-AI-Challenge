"""List immediate files in a dossier and classify them by extension."""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from src.config import SUPPORTED_EXTENSIONS


class FileRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    name: str
    extension: str
    kind: str
    size_bytes: int = Field(ge=0)


class FileRegistry(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    files: list[FileRecord]


def _claim_id_from_files(files: list[Path], folder_name: str) -> str:
    """Use the form's claim_id when available; otherwise use the folder name."""
    candidates = sorted(files, key=lambda p: (p.name.lower() != "claim.json", p.name.lower()))
    for path in candidates:
        if path.suffix.lower() != ".json":
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        claim_id = payload.get("claim_id") if isinstance(payload, dict) else None
        if isinstance(claim_id, str) and claim_id.strip():
            return claim_id.strip()
    return folder_name


def build_registry(claim_dir: str | Path) -> FileRegistry:
    """Return a registry for immediate files only; folders are ignored."""
    directory = Path(claim_dir)
    if not directory.is_dir():
        raise NotADirectoryError(f"Claim directory does not exist or is not a directory: {directory}")

    paths = sorted((entry for entry in directory.iterdir() if entry.is_file()), key=lambda p: p.name.lower())
    records: list[FileRecord] = []
    for path in paths:
        try:
            size = path.stat().st_size
        except OSError:
            size = 0
        extension = path.suffix.lower()
        records.append(
            FileRecord(
                path=str(path.resolve()),
                name=path.name,
                extension=extension,
                kind=SUPPORTED_EXTENSIONS.get(extension, "unknown"),
                size_bytes=size,
            )
        )
    return FileRegistry(claim_id=_claim_id_from_files(paths, directory.name), files=records)
