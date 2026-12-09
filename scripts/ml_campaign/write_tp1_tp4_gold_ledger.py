"""Create a deterministic DVC output proving the TP1-TP4 Gold toolchain."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
GOLD_FACT_SHA256 = "3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24"
GOLD_COMMIT = "89e9ba294ccd5c15c5065270afea4639dc33b0de"


def _git_value(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def build_ledger(root: Path = ROOT) -> dict:
    pointer_path = root / "data" / "mlops" / "gold_snapshot.dvc"
    pointer_text = pointer_path.read_text(encoding="utf-8")
    md5 = re.search(r"(?m)^\s*- md5: ([0-9a-f]{32}\.dir)$", pointer_text)
    size = re.search(r"(?m)^\s*size: (\d+)$", pointer_text)
    nfiles = re.search(r"(?m)^\s*nfiles: (\d+)$", pointer_text)
    if not (md5 and size and nfiles):
        raise ValueError("Gold DVC pointer is missing its directory hash, size, or file count")

    snapshot = root / "data" / "mlops" / "gold_snapshot"
    report_path = snapshot / "build" / "build_report.json"
    facts_path = snapshot / "build" / "fact_observation.csv"
    register_path = snapshot / "certification_register.csv"
    for path in (report_path, facts_path, register_path):
        if not path.is_file():
            raise FileNotFoundError(f"Certified Gold snapshot file is missing: {path.relative_to(root)}")

    build_report = json.loads(report_path.read_text(encoding="utf-8"))
    published_facts = int(build_report["published_facts"])
    with facts_path.open("r", encoding="utf-8-sig", newline="") as stream:
        fact_rows = sum(1 for _ in csv.DictReader(stream))
    files = [path for path in snapshot.rglob("*") if path.is_file()]
    actual_size = sum(path.stat().st_size for path in files)
    if fact_rows != published_facts:
        raise ValueError(f"Gold fact count mismatch: CSV={fact_rows}, report={published_facts}")
    if len(files) != int(nfiles.group(1)) or actual_size != int(size.group(1)):
        raise ValueError(
            f"Gold DVC directory mismatch: {len(files)} files/{actual_size} bytes, "
            f"pointer says {nfiles.group(1)} files/{size.group(1)} bytes"
        )
    if published_facts != 833_471:
        raise ValueError(f"Unexpected certified fact count: {published_facts}")

    branch = _git_value(root, "branch", "--show-current")
    experiment_name = os.environ.get("DVC_EXP_NAME", "")
    return {
        "schema_version": "1.0",
        "task": "TP1-TP4 reproducible toolchain and Gold ledger",
        "source_provider": "data.gov.ma",
        "training_performed": False,
        "git_commit": _git_value(root, "rev-parse", "HEAD"),
        "git_branch": branch or (f"dvc-experiment:{experiment_name}" if experiment_name else "detached-dvc-workspace"),
        "gold_commit": GOLD_COMMIT,
        "gold_sha256": GOLD_FACT_SHA256,
        "gold_dvc_md5": md5.group(1),
        "gold_dvc_size_bytes": int(size.group(1)),
        "gold_dvc_file_count": int(nfiles.group(1)),
        "gold_fact_count_reported": published_facts,
        "gold_fact_count_verified": fact_rows,
        "certification_register_sha256": hashlib.sha256(register_path.read_bytes()).hexdigest(),
        "mlflow_model_artifact_reference": {
            "run_id": "549cded377ba40b89b3dda8c77655ba5",
            "purpose": "TP3 artifact-tracking evidence; existing Gold-derived model artifact, not reevaluated",
            "artifact_paths": ["evaluation/", "models/"],
            "production_promotion": False,
        },
        "tp1_tooling": ["Git", "DVC", "MLflow", "pinned Python dependencies"],
        "tp2_pipeline": ["validate DVC Gold pointer", "verify snapshot fact count", "write reproducible ledger"],
        "tp3_tracking": ["existing MLflow run contains evaluation and model artifacts"],
        "tp4_versioning": ["Gold snapshot directory versioned by DVC", "ledger emitted as a DVC pipeline output"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reports" / "mlops" / "tp1_tp4_gold_ledger.json"
    )
    args = parser.parse_args()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(build_ledger(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
