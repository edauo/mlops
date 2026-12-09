"""Run one bounded H2O AutoML comparison on the DVC-tracked real CPI demo split."""

import argparse
import ctypes
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path
from statistics import mean

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ml_contract.core import sha256_file


def h2o_ice_path(path: Path) -> str:
    """Return a Java-safe H2O runtime path on Windows paths containing spaces."""
    resolved = str(path.resolve())
    if os.name != "nt" or " " not in resolved:
        return resolved
    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.windll.kernel32.GetShortPathNameW(resolved, buffer, len(buffer))
    if length == 0 or length >= len(buffer) or " " in buffer.value:
        raise RuntimeError(
            "H2O needs a Windows 8.3 short path for its ice_root, but this volume "
            "does not provide one. Choose an output directory whose path has no spaces."
        )
    return buffer.value


def score(actual, predicted):
    errors = [float(a) - float(p) for a, p in zip(actual, predicted, strict=True)]
    return {
        "mae": mean(abs(error) for error in errors),
        "rmse": (mean(error * error for error in errors)) ** 0.5,
    }


def run(split_dir: Path, output_dir: Path, *, max_runtime_secs: int = 90):
    split_manifest = json.loads((split_dir / "split_manifest.json").read_text(encoding="utf-8"))
    if split_manifest.get("training_performed") is not False:
        raise ValueError("Expected a preparation-only chronological split manifest")
    if split_manifest.get("source_provider") != "data.gov.ma":
        raise ValueError("Only data.gov.ma-derived data can be used")
    if split_manifest.get("frequency") != "monthly":
        raise ValueError("This TP6 demo runner is configured for monthly CPI data")
    target = split_manifest["target_column"]
    features = split_manifest["feature_columns"]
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
    if not set([target, *features, "period", "lag_1"]).issubset(train.columns):
        raise ValueError("AutoML dataset schema does not match the declared manifest")
    data_sha = split_manifest["dataset_sha256"]
    if max_runtime_secs < 10 or max_runtime_secs > 300:
        raise ValueError("AutoML time budget must be between 10 and 300 seconds")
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

    import h2o
    from h2o.automl import H2OAutoML
    import mlflow
    from mlflow.tracking import MlflowClient

    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        database = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{database}"
    mlflow.set_tracking_uri(tracking_uri)
    experiment_name = "beyond-numbers/automl/tp6/inflation-national/monthly"
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        artifact_location = (ROOT / "work" / "mlops" / "artifacts" / "automl" / "tp6").resolve().as_uri()
        experiment_id = client.create_experiment(experiment_name, artifact_location=artifact_location)
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)

    ice_root = output_dir / "h2o-ice"
    ice_root.mkdir(parents=True, exist_ok=True)
    h2o.init(
        nthreads=1, max_mem_size="3G", ice_root=h2o_ice_path(ice_root),
        strict_version_check=True,
    )
    try:
        train_frame = h2o.H2OFrame(train[[*features, target]])
        validation_frame = h2o.H2OFrame(validation[[*features, target]])
        test_frame = h2o.H2OFrame(test[[*features, target]])
        aml = H2OAutoML(
            max_models=5, max_runtime_secs=max_runtime_secs, seed=20261208,
            nfolds=0, sort_metric="MAE", stopping_metric="MAE", stopping_rounds=3,
            include_algos=["GLM", "DRF", "GBM"],
        )
        aml.train(
            x=features, y=target, training_frame=train_frame,
            validation_frame=validation_frame, leaderboard_frame=validation_frame,
        )
        predictions = aml.leader.predict(test_frame).as_data_frame()["predict"].tolist()
        truth = test[target].astype(float).tolist()
        model_metrics = score(truth, predictions)
        baseline_metrics = score(truth, test["lag_1"].astype(float).tolist())
        model_dir = output_dir / "models"
        model_dir.mkdir(parents=True, exist_ok=True)
        saved_model = h2o.save_model(model=aml.leader, path=str(model_dir), force=True)
        report = {
            "schema_version": "1.0", "task": "TP6 H2O AutoML educational comparison",
            "source_provider": "data.gov.ma", "gold_sha256": split_manifest["gold_sha256"],
            "dataset_sha256": data_sha, "git_commit": git_commit, "machine_id": machine_id,
            "python_version": platform.python_version(), "h2o_version": h2o.__version__,
            "seed": 20261208, "max_runtime_secs": max_runtime_secs, "max_models": 5,
            "nthreads": 1, "frequency": "monthly", "forecast_horizon": 1,
            "target": target, "features": features,
            "train_periods": split_manifest["partitions"]["train"],
            "validation_periods": split_manifest["partitions"]["validation"],
            "test_periods": split_manifest["partitions"]["test"],
            "leader_model_id": aml.leader.model_id, "saved_model_path": str(Path(saved_model).relative_to(ROOT)),
            "metrics": {"naive_lag_1": baseline_metrics, "h2o_automl": model_metrics},
            "promotion_decision": "not_evaluated; educational TP6 run is not a production candidate",
        }
        report_path = output_dir / "h2o_tp6_report.json"
        with mlflow.start_run(run_name="h2o-tp6-inflation-demo") as run_context:
            report["mlflow_run_id"] = run_context.info.run_id
            mlflow.log_params({
                "git_commit": git_commit, "dataset_sha256": data_sha, "gold_sha256": report["gold_sha256"],
                "seed": 20261208, "max_runtime_secs": max_runtime_secs, "max_models": 5,
                "nthreads": 1, "leader_model_id": aml.leader.model_id,
                "forecast_horizon": 1,
                "train_periods": json.dumps(report["train_periods"]),
                "validation_periods": json.dumps(report["validation_periods"]),
                "test_periods": json.dumps(report["test_periods"]), "machine_id": machine_id,
                "dvc_version": importlib.metadata.version("dvc"),
                "h2o_version": h2o.__version__,
                "hyperparameters": json.dumps({
                    "max_models": 5, "max_runtime_secs": max_runtime_secs,
                    "nfolds": 0, "include_algos": ["GLM", "DRF", "GBM"],
                }),
            })
            mlflow.log_metrics({
                "naive_test_mae": baseline_metrics["mae"],
                "naive_test_rmse": baseline_metrics["rmse"],
                "automl_test_mae": model_metrics["mae"],
                "automl_test_rmse": model_metrics["rmse"],
            })
            report_path.write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
            mlflow.log_artifact(str(report_path), artifact_path="evaluation")
            mlflow.log_artifact(str(saved_model), artifact_path="models")
            mlflow.set_tag("model_promoted", "false")
            mlflow.set_tag("run_id", run_context.info.run_id)
        return report
    finally:
        h2o.cluster().shutdown(prompt=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--splits", type=Path,
        default=ROOT / "work" / "mlops" / "automl-demo" / "inflation-national",
    )
    parser.add_argument(
        "--output", type=Path,
        default=ROOT / "work" / "mlops" / "automl-demo" / "h2o-tp6",
    )
    parser.add_argument("--max-runtime-secs", type=int, default=90)
    args = parser.parse_args()
    print(json.dumps(run(args.splits, args.output, max_runtime_secs=args.max_runtime_secs), indent=2))


if __name__ == "__main__":
    main()
