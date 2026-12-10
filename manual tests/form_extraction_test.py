"""Extract the values and field locators from folder_path/claim.json."""

import json
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.extraction.form_extractor import extract_form

# Change this one line to test your own dossier folder.
folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests")
# Example:
# folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests\my-example")

form_path = folder_path / "claim.json"
if not form_path.exists():
    form_path = folder_path / "claim_example.json"
if not form_path.exists():
    form_path = folder_path / "claim_example.json"
extraction = extract_form(form_path)
result = {
    "input_file": str(form_path),
    **extraction.model_dump(mode="json", exclude_none=True),
}
print(json.dumps(result, ensure_ascii=False, indent=2))

results_folder = Path(__file__).resolve().parent / "results manual test"
results_folder.mkdir(parents=True, exist_ok=True)
result_file = results_folder / "form_extraction_test_result.json"
result_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved result to: {result_file}")
