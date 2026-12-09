"""Prefect quality gate for completed TP5/TP6 pilots; it does not train models."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
os.environ.setdefault("PREFECT_HOME", str(ROOT / "work" / "mlops" / "prefect"))

import mlflow
from mlflow.tracking import MlflowClient
from prefect import flow, get_run_logger, task


DEFAULT_FLAML = ROOT / "work" / "mlops" / "automl-demo" / "flaml-tp5" / "flaml_tp5_report.json"
DEFAULT_H2O = ROOT / "work" / "mlops" / "automl-demo" / "h2o-tp6" / "h2o_tp6_report.json"
DEFAULT_OUTPUT = ROOT / "work" / "mlops" / "automl-demo" / "tp7-prefect-comparison" / "report.json"


def _read_report(path: Path) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("source_provider") != "data.gov.ma":
        raise ValueError(f"Rejected non-data.gov.ma report: {path}")
    if report.get("promotion_decision", "").startswith("approved"):
        raise ValueError("Educational AutoML pilots cannot be treated as approved production models")
    if not report.get("dataset_sha256") or not report.get("gold_sha256"):
        raise ValueError(f"Missing dataset/Gold provenance in {path}")
    return report


def compare_pilots(flaml: dict, h2o: dict) -> dict:
    """Compare recorded test scores; require both MAE and RMSE to improve."""
    for field in ("dataset_sha256", "gold_sha256", "train_periods", "validation_periods", "test_periods"):
        if flaml.get(field) != h2o.get(field):
            raise ValueError(f"TP5 and TP6 reports disagree on {field}")
    baseline = flaml["metrics"]["naive_lag_1"]
    if baseline != h2o["metrics"]["naive_lag_1"]:
        raise ValueError("TP5 and TP6 reports do not use the same test baseline")
    candidates = {
        "flaml": flaml["metrics"]["flaml_automl"],
        "h2o": h2o["metrics"]["h2o_automl"],
    }
    for name, metrics in {"baseline": baseline, **candidates}.items():
        for metric in ("mae", "rmse"):
            value = metrics.get(metric)
            if value is None or not math.isfinite(float(value)) or value < 0:
                raise ValueError(f"Invalid {metric} for {name}")

    qualified = [
        name for name, metrics in candidates.items()
        if metrics["mae"] < baseline["mae"] and metrics["rmse"] < baseline["rmse"]
    ]
    winner = min(qualified, key=lambda name: candidates[name]["mae"]) if qualified else "naive_lag_1"
    return {
        "schema_version": "1.0",
        "task": "TP7 Prefect post-run quality gate; no model training",
        "source_provider": "data.gov.ma",
        "gold_sha256": flaml["gold_sha256"],
        "dataset_sha256": flaml["dataset_sha256"],
        "periods": {
            "train": flaml["train_periods"],
            "validation": flaml["validation_periods"],
            "test": flaml["test_periods"],
        },
        "test_metrics": {"naive_lag_1": baseline, **candidates},
        "candidate_decisions": {
            name: "beats_baseline_on_mae_and_rmse" if name in qualified else "baseline_retained"
            for name in candidates
        },
        "reference_champion": winner,
        "production_promotion": False,
        "mlflow_runs": {
            "flaml": flaml["mlflow_run_id"],
            "h2o": h2o["mlflow_run_id"],
        },
        "limitations": [
            "Only 18 chronological test observations are available.",
            "This post-run gate documents the pilot; it does not establish robust generalization.",
            "No production model is approved by this educational workflow.",
        ],
    }


@task(name="Charger et valider les rapports TP5/TP6", retries=1, retry_delay_seconds=2)
def read_and_compare(flaml_path: Path, h2o_path: Path) -> dict:
    return compare_pilots(_read_report(flaml_path), _read_report(h2o_path))


@task(name="Ecrire le rapport de controle")
def write_report(report: dict, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


@task(name="Tracer le gate TP7 dans MLflow", retries=1, retry_delay_seconds=2)
def track_gate(report: dict, report_path: Path) -> str:
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        database = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{database}"
    mlflow.set_tracking_uri(tracking_uri)
    experiment_name = "beyond-numbers/mlops/tp7/automl-pilot-quality-gate"
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        artifact_location = (ROOT / "work" / "mlops" / "artifacts" / "tp7").resolve().as_uri()
        experiment_id = client.create_experiment(experiment_name, artifact_location=artifact_location)
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)
    try:
        commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        commit = "unknown"
    machine_id = hashlib.sha256(
        f"{platform.node()}|{platform.machine()}".encode("utf-8")
    ).hexdigest()[:16]
    with mlflow.start_run(run_name="tp7-automl-pilot-quality-gate") as run:
        report["git_commit"] = commit
        report["machine_id"] = machine_id
        report["mlflow_run_id"] = run.info.run_id
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mlflow.log_params({
            "git_commit": commit,
            "machine_id": machine_id,
            "gold_sha256": report["gold_sha256"],
            "dataset_sha256": report["dataset_sha256"],
            "flaml_run_id": report["mlflow_runs"]["flaml"],
            "h2o_run_id": report["mlflow_runs"]["h2o"],
            "reference_champion": report["reference_champion"],
            "production_promotion": False,
        })
        metrics = report["test_metrics"]
        for name, scores in metrics.items():
            mlflow.log_metrics({f"{name}_test_{metric}": float(value) for metric, value in scores.items()})
        mlflow.log_artifact(str(report_path), artifact_path="quality-gate")
        mlflow.set_tag("workflow", "prefect")
        mlflow.set_tag("model_promoted", "false")
        return run.info.run_id


@flow(name="Beyond Numbers - TP7 AutoML pilot quality gate", log_prints=True)
def validate_automl_pilots(
    flaml_path: Path = DEFAULT_FLAML,
    h2o_path: Path = DEFAULT_H2O,
    output: Path = DEFAULT_OUTPUT,
) -> dict:
    logger = get_run_logger()
    report = read_and_compare(flaml_path, h2o_path)
    path = write_report(report, output)
    run_id = track_gate(report, path)
    logger.info("Champion de reference=%s; aucun modele promu; MLflow=%s", report["reference_champion"], run_id)
    return {"report": str(path), "reference_champion": report["reference_champion"], "mlflow_run_id": run_id}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flaml", type=Path, default=DEFAULT_FLAML)
    parser.add_argument("--h2o", type=Path, default=DEFAULT_H2O)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    print(json.dumps(validate_automl_pilots(args.flaml, args.h2o, args.output), indent=2))


if __name__ == "__main__":
    main()
