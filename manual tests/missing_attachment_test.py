"""Validate a dossier you prepared with one declared attachment removed."""

import json
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.intake.validation import validate_claim

# Point this at a COPY of your dossier with one referenced attachment removed.
folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests\missing-example")

intake = validate_claim(folder_path)
result = intake.model_dump(mode="json")
print(json.dumps(result, ensure_ascii=False, indent=2))

results_folder = Path(__file__).resolve().parent / "results manual test"
results_folder.mkdir(parents=True, exist_ok=True)
result_file = results_folder / "missing_attachment_test_result.json"
result_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved result to: {result_file}")
