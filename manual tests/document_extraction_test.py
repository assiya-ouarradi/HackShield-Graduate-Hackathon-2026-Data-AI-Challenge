"""Extract facts from .txt and .pdf files directly inside folder_path."""

import json
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.extraction.document_extractor import extract_document

# Change this one line to test your own dossier folder.
folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests")

# Example:
# folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests\my-example")

document_paths = sorted([*folder_path.glob("*.txt"), *folder_path.glob("*.pdf")])
result = {
    "input_folder": str(folder_path),
    "documents": [
        {
            "file": document_path.name,
            "extraction": extract_document(document_path).model_dump(mode="json", exclude_none=True),
        }
        for document_path in document_paths
    ],
}
if not document_paths:
    result["error"] = "No .txt or .pdf document was found in this folder."

print(json.dumps(result, ensure_ascii=False, indent=2))

results_folder = Path(__file__).resolve().parent / "results manual test"
results_folder.mkdir(parents=True, exist_ok=True)
result_file = results_folder / "document_extraction_test_result.json"
result_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved result to: {result_file}")
