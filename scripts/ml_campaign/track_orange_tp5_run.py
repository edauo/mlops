"""Track a precomputed Orange3 TP5 pilot from the main MLflow environment."""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--model", type=Path, required=True)
    args = parser.parse_args()
    report = json.loads(args.report.read_text(encoding="utf-8"))
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        database = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{database}"
    mlflow.set_tracking_uri(tracking_uri)
    experiment_name = "beyond-numbers/automl/tp5/orange-inflation-national/monthly"
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        artifacts = (ROOT / "work" / "mlops" / "artifacts" / "automl" / "tp5-orange").resolve()
        experiment_id = client.create_experiment(experiment_name, artifact_location=artifacts.as_uri())
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)
    with mlflow.start_run(run_name="orange3-linear-inflation-validation") as run:
        report["mlflow_run_id"] = run.info.run_id
        report["mlflow_version"] = mlflow.__version__
        report["dvc_version"] = importlib.metadata.version("dvc")
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mlflow.log_params({
            "git_commit": report["git_commit"],
            "machine_id": report["machine_id"],
            "dataset_sha256": report["dataset_sha256"],
            "gold_sha256": report["gold_sha256"],
            "orange_version": report["orange_version"],
            "orange_python_version": report["orange_python_version"],
            "dvc_version": report["dvc_version"],
            "model_family": "Orange3.LinearRegressionLearner",
            "target": report["target"],
            "features": json.dumps(report["features"]),
            "hyperparameters": json.dumps(report["hyperparameters"], sort_keys=True),
            "train_periods": json.dumps(report["train_periods"], sort_keys=True),
            "validation_periods": json.dumps(report["validation_periods"], sort_keys=True),
            "test_periods": json.dumps(report["test_periods"], sort_keys=True),
            "production_promotion": False,
        })
        mlflow.log_metrics({
            f"{name}_validation_{metric}": float(value)
            for name, scores in report["validation_metrics"].items()
            for metric, value in scores.items()
        })
        mlflow.log_artifact(str(args.report), artifact_path="evaluation")
        mlflow.log_artifact(str(args.model), artifact_path="models")
        mlflow.set_tag("model_promoted", "false")
        mlflow.set_tag("evaluation_stage", "chronological_validation_only")
        print(f"MLFLOW_RUN_ID={run.info.run_id}")


if __name__ == "__main__":
    main()
