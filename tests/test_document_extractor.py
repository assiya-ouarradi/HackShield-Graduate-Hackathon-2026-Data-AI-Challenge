from pathlib import Path

from src.extraction.document_extractor import extract_document


def _minimal_pdf(text: str) -> bytes:
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        f"<< /Length {len(f'BT /F1 12 Tf 50 740 Td ({escaped}) Tj ET')} >>\nstream\nBT /F1 12 Tf 50 740 Td ({escaped}) Tj ET\nendstream".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode())
    output.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode())
    return bytes(output)


def test_sample_estimate_extracts_total_and_labels_without_invention():
    sample = Path(__file__).resolve().parents[1] / "data" / "sample-claim" / "repair-estimate.txt"
    result = extract_document(sample)
    assert result.status == "ok"
    total = next(item for item in result.observations if item.attributes.get("field") == "stated_total")
    assert total.attributes["amount_eur"] == 1850
    assert total.locator.startswith("line:")
    assert any(item.attributes.get("repair_zone") == "aile avant gauche et portiere avant gauche" for item in result.observations)
    assert not any(item.attributes.get("field") == "repair_item" for item in result.observations)


def test_estimate_keeps_item_amounts_and_mismatching_total(tmp_path):
    path = tmp_path / "estimate.txt"
    path.write_text("Pare-chocs: 100 EUR\nCapot: 200 EUR\nMontant total TTC: 450 EUR\n", encoding="utf-8")
    result = extract_document(path)
    item_amounts = [item.attributes["amount_eur"] for item in result.observations if item.attributes.get("field") == "repair_item"]
    mismatch = next(item for item in result.observations if "sum to" in item.claim)
    assert item_amounts == [100, 200]
    assert mismatch.attributes == {"listed_items_sum_eur": 300, "stated_total_eur": 450}


def test_empty_document_fails(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")
    assert extract_document(path).status == "failed"


def test_text_without_supported_fields_is_partial(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("This is readable narrative without a supported estimate field.", encoding="utf-8")
    result = extract_document(path)
    assert result.status == "partial"
    assert "no supported fields" in result.error


def test_generated_pdf_extracts_text_and_page_locator(tmp_path):
    path = tmp_path / "estimate.pdf"
    path.write_bytes(_minimal_pdf("Montant total TTC: 500 EUR"))
    result = extract_document(path)
    assert result.status == "ok"
    assert result.observations[0].attributes["amount_eur"] == 500
    assert result.observations[0].locator == "page:1"
