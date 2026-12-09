"""Optional local YOLO inference; never claims damage without model evidence."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from src.config import yolo_settings
from src.extraction.models import ExtractorResult, Observation
from src.vision.image_validator import validate_image

DAMAGE_LABEL_HINTS = ("damage", "dent", "scratch", "crack", "broken", "deformation")


def _load_model() -> tuple[Any | None, str | None]:
    model_name, weights_path = yolo_settings()
    if not weights_path or not Path(weights_path).is_file():
        return None, f"No local weights found for configured model '{model_name}'. Set VERICLAIM_YOLO_WEIGHTS to a damage-trained checkpoint."
    try:
        from ultralytics import YOLO
    except ImportError:
        return None, "Ultralytics is not installed; install the optional vision dependency to run YOLO."
    try:
        return YOLO(weights_path), None
    except Exception as exc:
        return None, f"Could not load configured YOLO weights: {exc}"


def _predict_source(path: Path) -> Any:
    if path.suffix.lower() != ".svg":
        return str(path)
    try:
        import cairosvg
        from PIL import Image
        from io import BytesIO

        png_bytes = cairosvg.svg2png(url=str(path))
        return Image.open(BytesIO(png_bytes)).convert("RGB")
    except ImportError as exc:
        raise RuntimeError("SVG inference requires cairosvg") from exc


def _class_names(model: Any) -> dict[int, str]:
    names = getattr(model, "names", {})
    if isinstance(names, list):
        return {index: str(value) for index, value in enumerate(names)}
    if isinstance(names, dict):
        return {int(index): str(value) for index, value in names.items()}
    return {}


def _red_color(value: str | None) -> bool:
    if not value:
        return False
    value = value.strip().lower()
    if value in {"red", "crimson", "tomato", "orangered"}:
        return True
    if re.fullmatch(r"#[0-9a-f]{6}", value):
        red, green, blue = (int(value[index : index + 2], 16) for index in (1, 3, 5))
        return red >= 150 and green <= 120 and blue <= 120 and red >= green * 1.4 and red >= blue * 1.4
    return False


def _svg_marked_regions(path: Path, source_name: str) -> list[Observation]:
    """Read explicit red vector marks as candidates, never as confirmed damage."""
    root = ET.parse(path).getroot()
    description = " ".join(
        (element.text or "").strip()
        for element in root.iter()
        if element.tag.rsplit("}", 1)[-1].lower() in {"title", "desc"} and (element.text or "").strip()
    )
    observations: list[Observation] = []
    supported_shapes = {"path", "polygon", "polyline", "rect", "ellipse", "circle"}
    for element in root.iter():
        tag = element.tag.rsplit("}", 1)[-1].lower()
        if tag not in supported_shapes:
            continue
        if not (_red_color(element.get("fill")) or _red_color(element.get("stroke"))):
            continue
        if tag in {"path", "polygon", "polyline"}:
            numeric_values = [float(value) for value in re.findall(r"[-+]?(?:\d*\.\d+|\d+\.?\d*)", element.get("d", element.get("points", "")))]
            if len(numeric_values) < 4:
                continue
            points = list(zip(numeric_values[0::2], numeric_values[1::2]))
            xs, ys = [point[0] for point in points], [point[1] for point in points]
            box = [min(xs), min(ys), max(xs), max(ys)]
        elif tag == "rect":
            x, y = float(element.get("x", 0)), float(element.get("y", 0))
            box = [x, y, x + float(element.get("width", 0)), y + float(element.get("height", 0))]
        else:
            cx, cy = float(element.get("cx", 0)), float(element.get("cy", 0))
            rx = float(element.get("r", element.get("rx", 0)))
            ry = float(element.get("r", element.get("ry", 0)))
            box = [cx - rx, cy - ry, cx + rx, cy + ry]
        rounded_box = [round(value, 2) for value in box]
        if rounded_box[2] - rounded_box[0] <= 0 or rounded_box[3] - rounded_box[1] <= 0:
            continue
        observations.append(
            Observation(
                claim=(
                    f"The SVG contains a red-highlighted candidate region at {rounded_box}; "
                    "this is an explicit vector mark, not a trained damage classification."
                ),
                attributes={
                    "damage_type": "synthetic_marked_region",
                    "box": rounded_box,
                    "description": description,
                    "method": "svg_red_region_heuristic",
                },
                source_file=source_name,
                source_type="image",
                locator="bbox:" + ",".join(str(value) for value in rounded_box),
                confidence=0.6,
            )
        )
    return observations


def detect_damage(file_record: Any) -> ExtractorResult:
    """Run a local damage-trained YOLO checkpoint when one is configured."""
    path = Path(getattr(file_record, "path", file_record))
    source_name = getattr(file_record, "name", path.name)
    validation = validate_image(path)
    if not validation.valid:
        return ExtractorResult(status="failed", error=f"Invalid image: {validation.reason}")

    model, error = _load_model()
    if path.suffix.lower() == ".svg" and model is None:
        try:
            marked_regions = _svg_marked_regions(path, source_name)
        except Exception as exc:
            return ExtractorResult(status="failed", error=f"SVG analysis failed: {exc}")
        if marked_regions:
            return ExtractorResult(
                status="partial",
                observations=marked_regions,
                error="SVG red-mark heuristic ran; confirm candidate regions with a damage-trained model or human review.",
            )
        return ExtractorResult(
            status="partial",
            error=f"No red-highlighted candidate region was present and no local damage model can assess SVG damage. {error or ''} This is not evidence of no damage.",
        )

    if model is None:
        return ExtractorResult(status="partial", error=error or "Damage model is unavailable")

    try:
        results = model.predict(source=_predict_source(path), verbose=False)
        names = _class_names(model)
        observations: list[Observation] = []
        for result in results or []:
            boxes = getattr(result, "boxes", None)
            if boxes is None:
                continue
            coordinates = boxes.xyxy.tolist() if hasattr(boxes.xyxy, "tolist") else boxes.xyxy
            confidences = boxes.conf.tolist() if hasattr(boxes.conf, "tolist") else boxes.conf
            classes = boxes.cls.tolist() if hasattr(boxes.cls, "tolist") else boxes.cls
            for box, confidence, class_id in zip(coordinates, confidences, classes):
                confidence = float(confidence)
                label = names.get(int(class_id), f"class-{int(class_id)}")
                if confidence < 0.25 or not any(hint in label.lower() for hint in DAMAGE_LABEL_HINTS):
                    continue
                rounded_box = [round(float(coordinate), 2) for coordinate in box]
                observations.append(
                    Observation(
                        claim=f"The configured damage model detected '{label}' with confidence {confidence:.2f}.",
                        attributes={"damage_type": label, "box": rounded_box, "confidence": confidence},
                        source_file=source_name,
                        source_type="image",
                        locator="bbox:" + ",".join(str(value) for value in rounded_box),
                        confidence=confidence,
                    )
                )
        if observations:
            return ExtractorResult(status="ok", observations=observations)
        return ExtractorResult(status="ok", observations=[], error="The configured model returned no damage detections")
    except Exception as exc:
        return ExtractorResult(status="failed", error=f"Damage inference failed: {exc}")
