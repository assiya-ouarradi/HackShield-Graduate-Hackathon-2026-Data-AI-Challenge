"""Part 1 command line pipeline: intake, deterministic extraction, EvidenceStore."""

from __future__ import annotations

import argparse
import json
import shutil
import tempfile
from pathlib import Path
import re
from typing import Any

from src.config import PROJECT_ROOT
from src.evidence.evidence_builder import build_evidence_store
from src.evidence.models import EvidenceStore
from src.evidence.validator import validate_evidence_store
from src.intake.validation import IntakeResult, validate_claim
from src.orchestrator import run_extractors


def run_pipeline(claim_dir: str | Path) -> EvidenceStore:
    """Run the complete Part 1 workflow and return a schema-valid store."""
    folder = Path(claim_dir)
    try:
        intake = validate_claim(folder)
    except NotADirectoryError as exc:
        intake = IntakeResult(
            claim_id=folder.name or "unknown-claim",
            files=[],
            missing=[f"claim dossier folder is unavailable: {exc}"],
            incomplete=[],
            can_proceed=False,
        )
    results = run_extractors(intake)
    store = build_evidence_store(intake, results)
    errors = validate_evidence_store(store)
    if errors:
        raise ValueError("Pipeline produced an invalid EvidenceStore:\n- " + "\n- ".join(errors))
    return store


def _materialize_synthetic_claims(dataset_dir: Path, temp_root: Path) -> list[Path]:
    claims_path = dataset_dir / "claims.json"
    claims = json.loads(claims_path.read_text(encoding="utf-8"))
    policies_path = dataset_dir / "policies.json"
    policies = json.loads(policies_path.read_text(encoding="utf-8")) if policies_path.exists() else []
    policies_by_id = {policy.get("policy_id"): policy for policy in policies if isinstance(policy, dict)}
    folders: list[Path] = []
    for claim in claims:
        claim_id = str(claim.get("claim_id", "unknown-claim"))
        folder = temp_root / claim_id
        folder.mkdir(parents=True, exist_ok=True)
        policy = policies_by_id.get(claim.get("policy_id"), {})
        incident = dict(claim.get("incident") or {})
        if "estimated_amount_eur" in claim:
            incident["estimated_amount_eur"] = claim["estimated_amount_eur"]
        normalized: dict[str, Any] = {
            "claim_id": claim_id,
            "domain": "auto",
            "incident": incident,
            "policy": {"policy_id": claim.get("policy_id")},
            "attachments": [],
        }
        if "coverage" in policy:
            normalized["policy"]["coverage"] = policy["coverage"]
        if "deductible_eur" in policy:
            normalized["policy"]["deductible_eur"] = policy["deductible_eur"]

        for reference in claim.get("attachments", []):
            source = (dataset_dir / str(reference)).resolve()
            name = Path(str(reference)).name
            normalized["attachments"].append({"type": Path(name).suffix.lstrip("."), "path": name})
            if source.is_file():
                shutil.copy2(source, folder / name)
        (folder / "claim.json").write_text(json.dumps(normalized, ensure_ascii=False, indent=2), encoding="utf-8")
        folders.append(folder)
    return folders


def run_synthetic_dataset(dataset_dir: str | Path) -> list[EvidenceStore]:
    """Run every entry in claims.json using its declared shared attachments."""
    directory = Path(dataset_dir)
    with tempfile.TemporaryDirectory(prefix="vericlaim-synthetic-") as temporary:
        claim_folders = _materialize_synthetic_claims(directory, Path(temporary))
        return [run_pipeline(folder) for folder in claim_folders]


def _write_store(store: EvidenceStore, output_dir: Path) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    safe_claim_id = re.sub(r"[^A-Za-z0-9_-]+", "-", store.claim_id).strip("-_") or "unknown-claim"
    output_path = output_dir / f"{safe_claim_id}.evidence-store.json"
    output_path.write_text(store.model_dump_json(indent=2), encoding="utf-8")
    return output_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the VeriClaim Part 1 evidence pipeline")
    parser.add_argument("claim_dir", nargs="?", help="Path to one claim dossier folder")
    parser.add_argument("--synthetic-dataset", help="Run every claim in a synthetic-dataset folder")
    parser.add_argument("--output-dir", default=str(PROJECT_ROOT / "outputs"), help="Directory for EvidenceStore JSON files")
    args = parser.parse_args(argv)
    if bool(args.claim_dir) == bool(args.synthetic_dataset):
        parser.error("provide exactly one claim_dir or --synthetic-dataset")

    output_dir = Path(args.output_dir)
    if args.synthetic_dataset:
        stores = run_synthetic_dataset(args.synthetic_dataset)
        for store in stores:
            written = _write_store(store, output_dir)
            print(store.model_dump_json(indent=2))
            print(f"Wrote {written}")
    else:
        store = run_pipeline(args.claim_dir)
        print(store.model_dump_json(indent=2))
        print(f"Wrote {_write_store(store, output_dir)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
