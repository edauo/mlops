"""Create a descriptive, held-out permutation explanation for the TP5 pilot."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
from pathlib import Path

import joblib
import mlflow
import pandas as pd
from mlflow.tracking import MlflowClient

ROOT = Path(__file__).resolve().parents[2]
sys_path = str(ROOT)
import sys

if sys_path not in sys.path:
    sys.path.insert(0, sys_path)

from app.ml_contract.core import sha256_file
from app.mlops.explainability import permutation_importance_mae

DEFAULT_SPLITS = ROOT / "work" / "mlops" / "automl-demo" / "inflation-national"
DEFAULT_MODEL = ROOT / "work" / "mlops" / "automl-demo" / "flaml-tp5" / "flaml_model.joblib"
DEFAULT_RUN_REPORT = ROOT / "work" / "mlops" / "automl-demo" / "flaml-tp5" / "flaml_tp5_report.json"
DEFAULT_OUTPUT = ROOT / "work" / "mlops" / "automl-demo" / "tp8-explainability" / "flaml_permutation_importance.json"


def build_explanation(split_dir: Path, model_path: Path, run_report_path: Path, *, repeats: int = 20) -> dict:
    manifest = json.loads((split_dir / "split_manifest.json").read_text(encoding="utf-8"))
    run_report = json.loads(run_report_path.read_text(encoding="utf-8"))
    if manifest.get("source_provider") != "data.gov.ma":
        raise ValueError("Only data.gov.ma-derived data is allowed")
    if manifest.get("dataset_sha256") != run_report.get("dataset_sha256"):
        raise ValueError("Split and FLAML report refer to different dataset versions")
    if sha256_file(model_path) != run_report.get("model_sha256"):
        raise ValueError("Model artifact checksum does not match the FLAML run report")
    features = manifest["feature_columns"]
    target = manifest["target_column"]
    test = pd.read_csv(split_dir / "test.csv")
    expected = manifest["partitions"]["test"]
    if (len(test) != expected["rows"] or test.period.min() != expected["start"]
            or test.period.max() != expected["end"]):
        raise ValueError("Held-out test partition does not match the split manifest")
    model = joblib.load(model_path)
    matrix = test[features].astype(float).values.tolist()
    truth = test[target].astype(float).tolist()

    def predict(rows):
        frame = pd.DataFrame(rows, columns=features)
        return model.predict(frame).tolist()

    explanation = permutation_importance_mae(
        predict, matrix, truth, features, repeats=repeats, seed=20261208,
    )
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    machine_id = hashlib.sha256(
        f"{platform.node()}|{platform.machine()}".encode("utf-8")
    ).hexdigest()[:16]
    return {
        "schema_version": "1.0",
        "task": "TP8 descriptive permutation importance for the frozen TP5 pilot",
        "source_provider": "data.gov.ma",
        "gold_sha256": manifest["gold_sha256"],
        "dataset_sha256": manifest["dataset_sha256"],
        "model_sha256": run_report["model_sha256"],
        "source_mlflow_run_id": run_report["mlflow_run_id"],
        "git_commit": commit,
        "machine_id": machine_id,
        "test_periods": expected,
        "observation_count": len(test),
        "explanation": explanation,
        "limitations": [
            "Uses the 18-point chronological test partition after the frozen model's final score was recorded.",
            "Descriptive predictive sensitivity only; it is not causal attribution.",
            "The short test window and correlated lag features make feature rankings unstable.",
            "This explanation does not change model selection or approve production promotion.",
        ],
        "production_promotion": False,
    }


def track_explanation(report: dict, report_path: Path) -> str:
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        database = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{database}"
    mlflow.set_tracking_uri(tracking_uri)
    experiment_name = "beyond-numbers/xai/tp8/inflation-national/monthly"
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        artifact_location = (ROOT / "work" / "mlops" / "artifacts" / "xai" / "tp8").resolve().as_uri()
        experiment_id = client.create_experiment(experiment_name, artifact_location=artifact_location)
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)
    with mlflow.start_run(run_name="tp8-flaml-heldout-permutation-importance") as run:
        report["mlflow_run_id"] = run.info.run_id
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mlflow.log_params({
            "git_commit": report["git_commit"],
            "machine_id": report["machine_id"],
            "gold_sha256": report["gold_sha256"],
            "dataset_sha256": report["dataset_sha256"],
            "model_sha256": report["model_sha256"],
            "source_mlflow_run_id": report["source_mlflow_run_id"],
            "method": report["explanation"]["method"],
            "seed": report["explanation"]["seed"],
            "repeats": report["explanation"]["repeats"],
            "test_observations": report["observation_count"],
            "production_promotion": False,
        })
        for item in report["explanation"]["features"]:
            mlflow.log_metrics({
                f"mae_increase_mean_{item['feature']}": item["mae_increase_mean"],
                f"mae_increase_std_{item['feature']}": item["mae_increase_std"],
            })
        mlflow.log_metric("heldout_baseline_mae", report["explanation"]["baseline_mae"])
        mlflow.log_artifact(str(report_path), artifact_path="explainability")
        mlflow.set_tag("causal_explanation", "false")
        mlflow.set_tag("model_promoted", "false")
        return run.info.run_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--splits", type=Path, default=DEFAULT_SPLITS)
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--run-report", type=Path, default=DEFAULT_RUN_REPORT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--repeats", type=int, default=20)
    args = parser.parse_args()
    if args.repeats < 2:
        parser.error("--repeats must be at least 2")
    report = build_explanation(args.splits, args.model, args.run_report, repeats=args.repeats)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report["mlflow_run_id"] = track_explanation(report, args.output)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
