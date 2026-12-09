"""Fit an Orange3 linear regression on train and score chronological validation only."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from statistics import mean

import joblib
from Orange.data import Table
from Orange.regression import LinearRegressionLearner
from Orange.version import version as orange_version


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SPLITS = ROOT / "work" / "mlops" / "automl-demo" / "inflation-national"
DEFAULT_ORANGE_DATA = ROOT / "work" / "mlops" / "automl-demo" / "orange-tp5"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _score(actual, predicted) -> dict:
    errors = [float(a) - float(p) for a, p in zip(actual, predicted, strict=True)]
    return {"mae": mean(abs(error) for error in errors), "rmse": mean(error * error for error in errors) ** 0.5}


def run(split_dir: Path, orange_data: Path) -> dict:
    manifest = json.loads((split_dir / "split_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("source_provider") != "data.gov.ma":
        raise ValueError("Only certified data.gov.ma-derived data may be used")
    if manifest.get("training_performed") is not False:
        raise ValueError("Expected a preparation-only chronological split manifest")
    train_path = orange_data / "train.tab"
    validation_path = orange_data / "validation.tab"
    train = Table.from_file(str(train_path))
    validation = Table.from_file(str(validation_path))
    features = manifest["feature_columns"]
    target = manifest["target_column"]
    if [var.name for var in train.domain.attributes] != features:
        raise ValueError("Orange train features do not match the split manifest")
    if [var.name for var in validation.domain.attributes] != features:
        raise ValueError("Orange validation features do not match the split manifest")
    if [var.name for var in train.domain.class_vars] != [target]:
        raise ValueError("Orange train target does not match the split manifest")
    if [var.name for var in validation.domain.class_vars] != [target]:
        raise ValueError("Orange validation target does not match the split manifest")
    if len(train) != manifest["partitions"]["train"]["rows"]:
        raise ValueError("Orange train row count does not match the split manifest")
    if len(validation) != manifest["partitions"]["validation"]["rows"]:
        raise ValueError("Orange validation row count does not match the split manifest")

    learner = LinearRegressionLearner()
    model = learner(train)
    predictions = [float(value) for value in model(validation).ravel()]
    actual = [float(value) for value in validation.Y.ravel()]
    baseline = [float(value) for value in validation.X[:, features.index("lag_1")].ravel()]
    scores = {"orange_linear_regression": _score(actual, predictions), "naive_lag_1": _score(actual, baseline)}
    wins = all(
        scores["orange_linear_regression"][metric] < scores["naive_lag_1"][metric]
        for metric in ("mae", "rmse")
    )

    orange_data.mkdir(parents=True, exist_ok=True)
    model_path = orange_data / "orange_linear_model.joblib"
    joblib.dump(model, model_path)
    try:
        git_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        git_commit = "unknown"
    machine_id = hashlib.sha256(
        f"{platform.node()}|{platform.machine()}".encode("utf-8")
    ).hexdigest()[:16]
    report = {
        "schema_version": "1.0",
        "task": "TP5 Orange3 linear regression validation pilot",
        "source_provider": "data.gov.ma",
        "gold_sha256": manifest["gold_sha256"],
        "dataset_sha256": manifest["dataset_sha256"],
        "train_periods": manifest["partitions"]["train"],
        "validation_periods": manifest["partitions"]["validation"],
        "test_periods": manifest["partitions"]["test"],
        "test_partition_read": False,
        "target": target,
        "features": features,
        "model_family": "Orange3.LinearRegressionLearner",
        "orange_version": orange_version,
        "orange_python_version": platform.python_version(),
        "hyperparameters": {"learner": "LinearRegressionLearner", "regularization": "none"},
        "validation_metrics": scores,
        "validation_decision": "candidate_beats_baseline" if wins else "keep_naive_lag_1",
        "promotion_decision": "not_evaluated; final chronological test remains untouched",
        "git_commit": git_commit,
        "machine_id": machine_id,
        "model_path": str(model_path.relative_to(ROOT)),
        "model_sha256": _sha256(model_path),
        "model_dvc_status": "local_pilot_artifact_not_added_to_DVC",
    }
    report_path = orange_data / "orange_tp5_validation_report.json"
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    configured_tracker = os.environ.get("MLFLOW_TRACKER_PYTHON")
    tracker_candidates = [
        Path(configured_tracker) if configured_tracker else None,
        ROOT / ".venv" / "Scripts" / "python.exe",
        ROOT.parent / "new-chat" / ".venv" / "Scripts" / "python.exe",
    ]
    tracker = next((candidate for candidate in tracker_candidates if candidate and candidate.is_file()), None)
    if tracker is None:
        raise FileNotFoundError(
            "MLflow tracking Python was not found; set MLFLOW_TRACKER_PYTHON "
            "to the Python executable that has mlflow and dvc installed"
        )
    tracker_script = ROOT / "scripts" / "ml_campaign" / "track_orange_tp5_run.py"
    tracked = subprocess.run(
        [str(tracker), str(tracker_script), "--report", str(report_path), "--model", str(model_path)],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    run_id = next(
        line.split("=", 1)[1] for line in tracked.stdout.splitlines()
        if line.startswith("MLFLOW_RUN_ID=")
    )
    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["mlflow_run_id"] = run_id
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", type=Path, default=DEFAULT_SPLITS)
    parser.add_argument("--orange-data", type=Path, default=DEFAULT_ORANGE_DATA)
    args = parser.parse_args()
    print(json.dumps(run(args.splits, args.orange_data), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
