"""Extract amounts and other stated facts from text estimates and PDFs."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from src.extraction.models import ExtractorResult, Observation

AMOUNT = r"((?:\d{1,3}(?:[ .\u00a0]\d{3})+|\d+)(?:[,.]\d{2})?)\s*(?:EUR|€)"
TOTAL_RE = re.compile(rf"(?:montant\s+total(?:\s+ttc)?|total(?:\s+ttc)?)\s*[:\-]?\s*{AMOUNT}", re.IGNORECASE)
GENERIC_AMOUNT_RE = re.compile(AMOUNT, re.IGNORECASE)


def _record_parts(file_record: Any) -> tuple[Path, str]:
    path = Path(getattr(file_record, "path", file_record))
    name = getattr(file_record, "name", path.name)
    return path, name


def _parse_amount(raw: str) -> float:
    compact = raw.replace("\u00a0", "").replace(" ", "")
    if "," in compact:
        compact = compact.replace(".", "").replace(",", ".")
    elif compact.count(".") > 0:
        last = compact.rsplit(".", 1)[1]
        compact = compact.replace(".", "") if len(last) == 3 else compact
    return float(compact)


def _read_pages(path: Path) -> list[tuple[int, str]]:
    if path.suffix.lower() != ".pdf":
        content = path.read_text(encoding="utf-8")
        return [(0, content)]
    try:
        import pdfplumber
    except ImportError as exc:
        raise RuntimeError("PDF extraction requires pdfplumber; install src/requirements.txt") from exc
    with pdfplumber.open(path) as pdf:
        return [(index + 1, page.extract_text() or "") for index, page in enumerate(pdf.pages)]


def extract_document(file_record: Any) -> ExtractorResult:
    """Extract estimate facts; text uses line locators and PDF uses page locators."""
    path, name = _record_parts(file_record)
    try:
        pages = _read_pages(path)
    except Exception as exc:
        return ExtractorResult(status="failed", error=f"Could not read document: {exc}")
    if not any(text.strip() for _, text in pages):
        return ExtractorResult(status="failed", error="Document is empty or contains no extractable text")

    observations: list[Observation] = []
    line_items: list[tuple[float, int, str]] = []
    stated_totals: list[tuple[float, int, str]] = []
    for page_number, text in pages:
        for line_number, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if not stripped:
                continue
            locator = f"page:{page_number}" if page_number else f"line:{line_number}"
            lower = stripped.lower()

            total_match = TOTAL_RE.search(stripped)
            if total_match:
                amount = _parse_amount(total_match.group(1))
                stated_totals.append((amount, page_number or line_number, locator))
                observations.append(
                    Observation(
                        claim=f"The estimate states a total of {amount:g} EUR.",
                        attributes={"amount_eur": amount, "field": "stated_total"},
                        source_file=name,
                        source_type="pdf",
                        locator=locator,
                        confidence=0.98,
                    )
                )
            elif (amount_match := GENERIC_AMOUNT_RE.search(stripped)) and not any(
                word in lower for word in ("date", "reference", "ref:")
            ):
                amount = _parse_amount(amount_match.group(1))
                label = stripped[: amount_match.start()].strip(" :-\t") or "Repair item"
                line_items.append((amount, page_number or line_number, label))
                observations.append(
                    Observation(
                        claim=f"The estimate lists {label} at {amount:g} EUR.",
                        attributes={"amount_eur": amount, "item": label, "field": "repair_item"},
                        source_file=name,
                        source_type="pdf",
                        locator=locator,
                        confidence=0.95,
                    )
                )

            for label, pattern, attribute in (
                ("Reference", r"^(?:reference|référence|ref)\s*:\s*(.+)$", "reference"),
                ("Vehicle", r"^v[eé]hicule\s*:\s*(.+)$", "vehicle"),
                ("Repair zone", r"^zone\s*:\s*(.+)$", "repair_zone"),
                ("Estimate date", r"^date du devis\s*:\s*(.+)$", "estimate_date"),
            ):
                match = re.match(pattern, stripped, re.IGNORECASE)
                if match:
                    value = match.group(1).strip()
                    observations.append(
                        Observation(
                            claim=f"The estimate states {label.lower()}: {value}.",
                            attributes={attribute: value},
                            source_file=name,
                            source_type="pdf",
                            locator=locator,
                            confidence=0.94,
                        )
                    )

    if line_items and stated_totals:
        item_sum = sum(amount for amount, _, _ in line_items)
        for total, _, locator in stated_totals:
            if round(item_sum, 2) != round(total, 2):
                observations.append(
                    Observation(
                        claim=f"The listed repair items sum to {item_sum:g} EUR, while the estimate states {total:g} EUR total.",
                        attributes={"listed_items_sum_eur": item_sum, "stated_total_eur": total},
                        source_file=name,
                        source_type="pdf",
                        locator=locator,
                        confidence=0.98,
                    )
                )

    if not observations:
        return ExtractorResult(status="partial", error="Document text was readable, but no supported fields were found")
    return ExtractorResult(status="ok", observations=observations)
