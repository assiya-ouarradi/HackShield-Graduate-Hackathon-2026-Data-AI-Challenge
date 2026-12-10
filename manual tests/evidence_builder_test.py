"""Build a schema-checked EvidenceStore from the dossier at folder_path."""

import json
import sys
from pathlib import Path

project_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(project_root))

from src.evidence.evidence_builder import build_evidence_store
from src.evidence.validator import validate_evidence_store
from src.intake.validation import validate_claim
from src.orchestrator import run_extractors

# Change this one line to use the same dossier as the other manual tests.
folder_path = Path(r"C:\Users\hp\Desktop\hackathon\branch-AirFryer\manual tests\data tests")

intake = validate_claim(folder_path)
extractor_results = run_extractors(intake)
store = build_evidence_store(intake, extractor_results)
schema_errors = validate_evidence_store(store)

result = store.model_dump(mode="json")
result_json = json.dumps(result, ensure_ascii=False, indent=2)

print(f"Intake can proceed: {intake.can_proceed}")
print(f"Extractor results: {len(extractor_results)}")
print(f"Evidence records: {len(store.evidences)}")
print(f"Schema valid: {not schema_errors}")
if schema_errors:
    print("Schema errors:", schema_errors)
print("\nEvidenceStore:")
print(result_json)

results_folder = Path(__file__).resolve().parent / "results manual test"
results_folder.mkdir(parents=True, exist_ok=True)
result_file = results_folder / "evidence_builder_test_result.json"
result_file.write_text(result_json, encoding="utf-8")
print(f"\nSaved result to: {result_file}")
