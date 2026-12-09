"""Run bounded FLAML AutoML with chronological validation/test on the certified CPI demo."""

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from statistics import mean

import joblib
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ml_contract.core import sha256_file


def score(actual, predicted):
    errors = [float(a) - float(p) for a, p in zip(actual, predicted, strict=True)]
    return {
        "mae": mean(abs(error) for error in errors),
        "rmse": (mean(error * error for error in errors)) ** 0.5,
    }


def run(split_dir: Path, output_dir: Path, *, time_budget: int = 60):
    split_manifest = json.loads((split_dir / "split_manifest.json").read_text(encoding="utf-8"))
    if split_manifest.get("training_performed") is not False:
        raise ValueError("Expected a preparation-only chronological split manifest")
    if split_manifest.get("source_provider") != "data.gov.ma":
        raise ValueError("Only data.gov.ma-derived data can be used")
    target, features = split_manifest["target_column"], split_manifest["feature_columns"]
    train, validation, test = [
        pd.read_csv(split_dir / f"{name}.csv") for name in ("train", "validation", "test")
    ]
    if not (train.period.max() < validation.period.min()
            and validation.period.max() < test.period.min()):
        raise ValueError("Train/validation/test chronology is invalid")
    for name, frame in zip(("train", "validation", "test"), (train, validation, test), strict=True):
        expected = split_manifest["partitions"][name]
        if (len(frame) != expected["rows"] or frame.period.min() != expected["start"]
                or frame.period.max() != expected["end"]):
            raise ValueError(f"{name} partition does not match split manifest")
    if not 10 <= time_budget <= 180:
        raise ValueError("FLAML time budget must be between 10 and 180 seconds")

    from flaml import AutoML
    import mlflow
    from mlflow.tracking import MlflowClient

    output_dir.mkdir(parents=True, exist_ok=True)
    try:
        git_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        git_commit = "unknown"
    machine_id = hashlib.sha256(
        f"{platform.node()}|{platform.machine()}".encode("utf-8")
    ).hexdigest()[:16]
    dataset_sha = split_manifest["dataset_sha256"]
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        database = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{database}"
    mlflow.set_tracking_uri(tracking_uri)
    experiment_name = "beyond-numbers/automl/tp5/inflation-national/monthly"
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        artifact_location = (ROOT / "work" / "mlops" / "artifacts" / "automl" / "tp5").resolve().as_uri()
        experiment_id = client.create_experiment(experiment_name, artifact_location=artifact_location)
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)

    automl = AutoML()
    automl.fit(
        X_train=train[features], y_train=train[target].astype(float),
        X_val=validation[features], y_val=validation[target].astype(float),
        task="regression", eval_method="holdout", metric="mae", time_budget=time_budget,
        estimator_list=["rf", "extra_tree"], n_jobs=1, seed=20261208,
        retrain_full=False, verbose=0,
    )
    model_metrics = score(test[target], automl.predict(test[features]))
    baseline_metrics = score(test[target], test["lag_1"])
    model_path = output_dir / "flaml_model.joblib"
    joblib.dump(automl.model.estimator, model_path)
    report = {
        "schema_version": "1.0", "task": "TP5 FLAML AutoML educational comparison",
        "source_provider": "data.gov.ma", "gold_sha256": split_manifest["gold_sha256"],
        "dataset_sha256": dataset_sha, "git_commit": git_commit, "machine_id": machine_id,
        "python_version": platform.python_version(), "flaml_version": importlib.metadata.version("flaml"),
        "dvc_version": importlib.metadata.version("dvc"), "seed": 20261208,
        "time_budget_seconds": time_budget, "n_jobs": 1, "forecast_horizon": 1,
        "estimators": ["rf", "extra_tree"], "best_estimator": automl.best_estimator,
        "best_config": automl.best_config, "target": target, "features": features,
        "train_periods": split_manifest["partitions"]["train"],
        "validation_periods": split_manifest["partitions"]["validation"],
        "test_periods": split_manifest["partitions"]["test"],
        "metrics": {"naive_lag_1": baseline_metrics, "flaml_automl": model_metrics},
        "model_sha256": sha256_file(model_path),
        "promotion_decision": "not_evaluated; educational TP5 run is not a production candidate",
    }
    report_path = output_dir / "flaml_tp5_report.json"
    with mlflow.start_run(run_name="flaml-tp5-inflation-demo") as run_context:
        report["mlflow_run_id"] = run_context.info.run_id
        mlflow.log_params({
            "git_commit": git_commit, "dataset_sha256": dataset_sha,
            "gold_sha256": report["gold_sha256"], "seed": 20261208,
            "time_budget_seconds": time_budget, "n_jobs": 1,
            "forecast_horizon": 1,
            "best_estimator": automl.best_estimator,
            "best_config": json.dumps(automl.best_config, sort_keys=True),
            "train_periods": json.dumps(report["train_periods"]),
            "validation_periods": json.dumps(report["validation_periods"]),
            "test_periods": json.dumps(report["test_periods"]), "machine_id": machine_id,
        })
        mlflow.log_metrics({
            "naive_test_mae": baseline_metrics["mae"],
            "naive_test_rmse": baseline_metrics["rmse"],
            "automl_test_mae": model_metrics["mae"],
            "automl_test_rmse": model_metrics["rmse"],
        })
        report_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2, default=str) + "\n", encoding="utf-8"
        )
        mlflow.log_artifact(str(report_path), artifact_path="evaluation")
        mlflow.log_artifact(str(model_path), artifact_path="models")
        mlflow.set_tag("model_promoted", "false")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--splits", type=Path,
        default=ROOT / "work" / "mlops" / "automl-demo" / "inflation-national",
    )
    parser.add_argument(
        "--output", type=Path,
        default=ROOT / "work" / "mlops" / "automl-demo" / "flaml-tp5",
    )
    parser.add_argument("--time-budget", type=int, default=60)
    args = parser.parse_args()
    print(json.dumps(run(args.splits, args.output, time_budget=args.time_budget), indent=2))


if __name__ == "__main__":
    main()
