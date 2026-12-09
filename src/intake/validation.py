"""Validate file readability, format, completeness, and required modalities."""

from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Literal

from pydantic import BaseModel, ConfigDict

from src.config import MAX_FILE_SIZE_BYTES, SUPPORTED_EXTENSIONS
from src.intake.file_registry import FileRecord, build_registry

REQUIRED_FORM_FIELDS = (
    "claim_id",
    "incident.date",
    "incident.location",
    "incident.description",
    "incident.estimated_amount_eur",
    "policy.policy_id",
    "policy.coverage",
    "policy.deductible_eur",
)
REQUIRED_FILE_KINDS = ("json_form", ("pdf", "text", "image"))


class IntakeFile(BaseModel):
    model_config = ConfigDict(extra="forbid")

    path: str
    name: str
    kind: str
    status: Literal["valid", "invalid"]
    reason: str
    processable: bool = True


class IncompleteField(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file: str
    field: str


class IntakeResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    claim_id: str
    files: list[IntakeFile]
    missing: list[str]
    incomplete: list[IncompleteField]
    can_proceed: bool


def _svg_dimensions(path: Path) -> tuple[int, int]:
    root = ET.parse(path).getroot()
    if root.tag.rsplit("}", 1)[-1].lower() != "svg":
        raise ValueError("The document root is not SVG")

    def dimension(value: str | None) -> int:
        if not value:
            raise ValueError("SVG width/height is missing")
        match = re.match(r"^\s*(\d+(?:\.\d+)?)", value)
        if not match:
            raise ValueError("SVG width/height is not numeric")
        return int(float(match.group(1)))

    width, height = dimension(root.get("width")), dimension(root.get("height"))
    if width <= 0 or height <= 0:
        raise ValueError("SVG dimensions must be positive")
    return width, height


def _filetype_mime(data: bytes) -> str | None:
    """Use filetype when installed, with common magic signatures as fallback."""
    try:
        import filetype  # type: ignore[import-not-found]

        detected = filetype.guess(data)
        if detected:
            return detected.mime
    except ImportError:
        pass
    signatures = (
        (b"%PDF-", "application/pdf"),
        (b"\x89PNG\r\n\x1a\n", "image/png"),
        (b"\xff\xd8\xff", "image/jpeg"),
        (b"GIF87a", "image/gif"),
        (b"GIF89a", "image/gif"),
        (b"BM", "image/bmp"),
        (b"II*\x00", "image/tiff"),
        (b"MM\x00*", "image/tiff"),
        (b"RIFF", "image/webp"),
    )
    for signature, mime in signatures:
        if data.startswith(signature) and (mime != "image/webp" or data[8:12] == b"WEBP"):
            return mime
    return None


def _validate_content(record: FileRecord, data: bytes) -> str:
    ext = record.extension
    if ext == ".json":
        try:
            payload = json.loads(data.decode("utf-8"))
        except (UnicodeError, json.JSONDecodeError) as exc:
            raise ValueError(f"invalid UTF-8 JSON: {exc}") from exc
        if not isinstance(payload, dict):
            raise ValueError("JSON root must be an object")
        return "Valid JSON object"

    if ext == ".txt":
        try:
            text = data.decode("utf-8")
        except UnicodeError as exc:
            raise ValueError("text file is not valid UTF-8") from exc
        if any(ord(char) < 32 and char not in "\r\n\t\f" for char in text):
            raise ValueError("text file contains binary control characters")
        return "Valid UTF-8 text"

    if ext == ".pdf":
        if _filetype_mime(data) != "application/pdf":
            raise ValueError("file content is not a PDF matching its .pdf extension")
        return "Valid PDF signature"

    if ext == ".svg":
        try:
            width, height = _svg_dimensions(Path(record.path))
        except (ET.ParseError, OSError, ValueError) as exc:
            raise ValueError(f"invalid SVG image: {exc}") from exc
        return f"Valid SVG image ({width}x{height})"

    mime = _filetype_mime(data)
    ext_to_mime = {
        ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".gif": "image/gif", ".webp": "image/webp", ".bmp": "image/bmp",
        ".tif": "image/tiff", ".tiff": "image/tiff",
    }
    if mime != ext_to_mime.get(ext):
        raise ValueError(f"file content type {mime or 'unknown'} does not match {ext}")
    try:
        from PIL import Image

        with Image.open(record.path) as image:
            image.verify()
    except Exception as exc:  # Pillow raises several format-specific exceptions.
        raise ValueError(f"image cannot be decoded: {exc}") from exc
    return f"Valid {mime} image"


def _get_path(payload: object, path: str) -> object:
    current = payload
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


def _form_payload(record: FileRecord) -> dict | None:
    if record.kind != "json_form":
        return None
    try:
        payload = json.loads(Path(record.path).read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None
    # The sample folder includes an expected-output JSON beside the input form.
    # It is a reference artifact, not a claim form, and must not be extracted.
    if not isinstance(payload, dict) or not isinstance(payload.get("incident"), dict):
        return None
    return payload


def validate_claim(claim_dir: str | Path) -> IntakeResult:
    """Validate a dossier and report invalid, missing, and incomplete inputs."""
    registry = build_registry(claim_dir)
    intake_files: list[IntakeFile] = []
    valid_records: list[FileRecord] = []
    for record in registry.files:
        if record.kind == "unknown" or record.extension not in SUPPORTED_EXTENSIONS:
            status, reason = "invalid", f"Unsupported file extension: {record.extension or '(none)'}"
        elif record.size_bytes == 0:
            status, reason = "invalid", "File is empty"
        elif record.size_bytes > MAX_FILE_SIZE_BYTES:
            status, reason = "invalid", f"File exceeds size limit ({MAX_FILE_SIZE_BYTES} bytes)"
        else:
            try:
                data = Path(record.path).read_bytes()
                reason = _validate_content(record, data)
                status = "valid"
                valid_records.append(record)
            except (OSError, ValueError) as exc:
                status, reason = "invalid", str(exc)

        payload = _form_payload(record) if status == "valid" else None
        processable = record.kind != "json_form" or payload is not None
        if record.kind == "json_form" and status == "valid" and not processable:
            reason += "; valid JSON reference file, not a claim form"
        intake_files.append(
            IntakeFile(
                path=record.path,
                name=record.name,
                kind=record.kind,
                status=status,  # type: ignore[arg-type]
                reason=reason,
                processable=processable,
            )
        )

    valid_forms: list[tuple[FileRecord, dict]] = []
    incomplete: list[IncompleteField] = []
    status_by_path = {item.path: item.status for item in intake_files}
    for record in registry.files:
        payload = _form_payload(record) if status_by_path.get(record.path) == "valid" else None
        if payload is None:
            continue
        valid_forms.append((record, payload))
        for field in REQUIRED_FORM_FIELDS:
            value = _get_path(payload, field)
            if value is None or (isinstance(value, str) and not value.strip()):
                incomplete.append(IncompleteField(file=record.name, field=field))

    valid_secondary = [
        record for record in valid_records
        if record.kind in {"pdf", "text", "image"}
    ]
    missing: list[str] = []
    if not valid_forms:
        missing.append("claim form (JSON with an incident object)")
    if not valid_secondary:
        missing.append("one additional modality (PDF, text, or image)")

    known_names = {record.name for record in registry.files}
    for record, payload in valid_forms:
        attachments = payload.get("attachments", [])
        if not isinstance(attachments, list):
            continue
        for attachment in attachments:
            if not isinstance(attachment, dict) or not isinstance(attachment.get("path"), str):
                continue
            relative_name = attachment["path"]
            windows_path = PureWindowsPath(relative_name)
            posix_path = PurePosixPath(relative_name)
            if windows_path.is_absolute() or posix_path.is_absolute() or ".." in windows_path.parts or ".." in posix_path.parts:
                missing.append(f"attachment:{relative_name} (outside the dossier folder)")
            elif relative_name not in known_names:
                missing.append(f"attachment:{relative_name}")

    has_invalid_input = any(item.status == "invalid" for item in intake_files)
    can_proceed = bool(valid_forms and valid_secondary and not missing and not incomplete and not has_invalid_input)
    return IntakeResult(
        claim_id=registry.claim_id,
        files=intake_files,
        missing=missing,
        incomplete=incomplete,
        can_proceed=can_proceed,
    )
