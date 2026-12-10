"""List and classify the files inside folder_path."""

import json
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.intake.file_registry import build_registry

# Change this one line to test your own dossier folder.
folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests")
# Example:
# folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests\my-example")

registry = build_registry(folder_path)
result = registry.model_dump(mode="json")
print(json.dumps(result, ensure_ascii=False, indent=2))

results_folder = Path(__file__).resolve().parent / "results manual test"
results_folder.mkdir(parents=True, exist_ok=True)
result_file = results_folder / "registry_test_result.json"
result_file.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nSaved result to: {result_file}")
