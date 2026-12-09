"""Register the already-evaluated last-value baseline as an MLflow candidate.

This script does not fit a model and never assigns a production alias.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
from pathlib import Path

import mlflow
import pandas as pd
from mlflow.models import ModelSignature
from mlflow.types import ColSpec, Schema
from mlflow.tracking import MlflowClient


ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "work" / "mlops" / "automl-demo" / "inflation-national" / "train.csv"
MODEL_NAME = "BeyondNumbersInflationNaiveBaseline"
ALIAS = "candidate"


class LastValueBaseline(mlflow.pyfunc.PythonModel):
    """One-step baseline: repeat the last value from the supplied history."""

    def predict(self, context, model_input: pd.DataFrame, params=None) -> pd.DataFrame:
        predictions = []
        for serialized in model_input["history_json"]:
            history = json.loads(serialized)
            if not isinstance(history, list) or not history:
                raise ValueError("history_json must encode a non-empty list")
            predictions.append(float(history[-1]))
        return pd.DataFrame({"prediction": predictions})


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracking-uri", default=os.environ.get("MLFLOW_TRACKING_URI"))
    args = parser.parse_args()
    tracking_uri = args.tracking_uri
    if not tracking_uri:
        db = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{db}"
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)

    rows = list(csv.DictReader(DATASET.open("r", encoding="utf-8", newline="")))
    history = [float(row["target_yoy_percent"]) for row in rows[-12:]]
    if len(history) != 12:
        raise ValueError("The real Gold-derived monthly training history must contain 12 points")
    example = pd.DataFrame({"history_json": [json.dumps(history, separators=(",", ":"))]})
    signature = ModelSignature(
        inputs=Schema([ColSpec("string", "history_json")]),
        outputs=Schema([ColSpec("double", "prediction")]),
    )
    experiment_name = "beyond-numbers/tp3/model-registry/inflation-naive-baseline"
    experiment = client.get_experiment_by_name(experiment_name)
    experiment_id = experiment.experiment_id if experiment else client.create_experiment(experiment_name)
    mlflow.set_experiment(experiment_id=experiment_id)

    with mlflow.start_run(run_name="tp3-register-last-value-candidate") as run:
        model_info = mlflow.pyfunc.log_model(
            name="inflation-naive-lag1-baseline",
            python_model=LastValueBaseline(),
            signature=signature,
            input_example=example,
            pip_requirements=["mlflow==3.16.1", "pandas==3.1.1"],
            metadata={
                "source_provider": "data.gov.ma",
                "gold_sha256": "3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24",
                "training_performed": False,
                "production_promotion": False,
            },
        )
        version = mlflow.register_model(model_info.model_uri, MODEL_NAME, await_registration_for=60)
        client.set_registered_model_alias(MODEL_NAME, ALIAS, version.version)
        client.set_model_version_tag(MODEL_NAME, version.version, "promotion_status", "candidate_only")
        client.set_model_version_tag(MODEL_NAME, version.version, "production_promotion", "false")
        mlflow.log_params({
            "model_role": "deterministic_last_value_baseline",
            "frequency": "monthly",
            "horizon": 1,
            "gold_sha256": "3a535e20e15f95e037bf643b5f3b0051fadf4f7ba4f278f42c66006ef0c7ca24",
            "dataset_sha256": "57de784357c5638054f60b11a145f72ee384837a8b320f6477398a46791c737f",
            "registry_alias": ALIAS,
            "production_promotion": False,
        })
        mlflow.log_metric("previous_chronological_test_mae", 0.5002)
        mlflow.log_metric("previous_chronological_test_rmse", 0.6399)
        mlflow.set_tag("promotion_status", "candidate_only")
        mlflow.set_tag("training_performed", "false")
        mlflow.set_tag("data_source", "data.gov.ma-certified Gold")

        loaded = mlflow.pyfunc.load_model(f"models:/{MODEL_NAME}@{ALIAS}")
        predicted = float(loaded.predict(example).iloc[0]["prediction"])
        expected = history[-1]
        if predicted != expected:
            raise AssertionError(f"Registered baseline mismatch: {predicted} != {expected}")
        result = {
            "experiment": experiment_name,
            "run_id": run.info.run_id,
            "registered_model": MODEL_NAME,
            "version": version.version,
            "alias": ALIAS,
            "one_step_prediction_verified": predicted,
            "production_promotion": False,
            "training_performed": False,
        }
        result_path = ROOT / "work" / "mlops" / "tp1-tp4-demo" / "tp3_registry_result.json"
        result_path.parent.mkdir(parents=True, exist_ok=True)
        result_path.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        mlflow.log_artifact(str(result_path), artifact_path="registry")
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
