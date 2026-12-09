"""Track the TP1-TP4 Gold/DVC pipeline evidence in the worktree MLflow DB."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
from pathlib import Path

import mlflow
from mlflow.tracking import MlflowClient


ROOT = Path(__file__).resolve().parents[2]
EXPERIMENT_NAME = "beyond-numbers/mlops/tp1-tp4/toolchain-audit"
EXISTING_MODEL_RUN = "549cded377ba40b89b3dda8c77655ba5"
REGISTRY_RESULT = ROOT / "work" / "mlops" / "tp1-tp4-demo" / "tp3_registry_result.json"


def _git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def run_demo(ledger_path: Path) -> dict:
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        db = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{db}"
    mlflow.set_tracking_uri(tracking_uri)
    client = MlflowClient(tracking_uri=tracking_uri)

    model_run = client.get_run(EXISTING_MODEL_RUN)
    artifact_paths = {entry.path for entry in client.list_artifacts(EXISTING_MODEL_RUN)}
    if model_run.info.status != "FINISHED" or not {"evaluation", "models"}.issubset(artifact_paths):
        raise ValueError("The existing tracked model run is missing its evaluation/model artifacts")
    registry_result = json.loads(REGISTRY_RESULT.read_text(encoding="utf-8"))
    candidate_version = client.get_model_version_by_alias(
        registry_result["registered_model"], registry_result["alias"]
    )
    if str(candidate_version.version) != str(registry_result["version"]):
        raise ValueError("The MLflow candidate alias does not resolve to the expected model version")

    experiment = client.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        artifact_root = (ROOT / "work" / "mlops" / "artifacts" / "tp1-tp4-demo").resolve()
        experiment_id = client.create_experiment(EXPERIMENT_NAME, artifact_location=artifact_root.as_uri())
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)

    machine_id = hashlib.sha256(
        f"{platform.node()}|{platform.machine()}".encode("utf-8")
    ).hexdigest()[:16]
    audit = {
        "schema_version": "1.0",
        "task": "TP1-TP4 toolbox, pipeline, MLflow artifact and DVC evidence",
        "ledger": ledger,
        "tracked_model_run": {
            "run_id": EXISTING_MODEL_RUN,
            "status": model_run.info.status,
            "artifact_groups": sorted(artifact_paths),
            "production_promotion": False,
        },
        "registered_candidate": registry_result,
        "dvc_experiment_name": "tp4-gold-version-ledger",
        "mlflow_experiment": EXPERIMENT_NAME,
    }
    out_dir = ROOT / "work" / "mlops" / "tp1-tp4-demo"
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_path = out_dir / "mlflow_audit.json"
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with mlflow.start_run(run_name="tp1-tp4-certified-gold-toolchain") as run:
        mlflow.log_params({
            "git_commit": _git("rev-parse", "HEAD"),
            "git_branch": _git("branch", "--show-current"),
            "dvc_version": importlib.metadata.version("dvc"),
            "mlflow_version": mlflow.__version__,
            "python_version": platform.python_version(),
            "machine_id": machine_id,
            "gold_dvc_md5": ledger["gold_dvc_md5"],
            "gold_sha256": ledger["gold_sha256"],
            "dvc_experiment_name": "tp4-gold-version-ledger",
            "tracked_model_run_id": EXISTING_MODEL_RUN,
            "registered_model_name": registry_result["registered_model"],
            "registered_model_version": registry_result["version"],
            "registered_model_alias": registry_result["alias"],
            "model_promotion": False,
        })
        mlflow.log_metric("verified_gold_facts", ledger["gold_fact_count_verified"])
        mlflow.log_metric("model_artifact_groups_verified", len(artifact_paths))
        mlflow.log_artifact(str(ledger_path), artifact_path="dvc")
        mlflow.log_artifact(str(audit_path), artifact_path="mlflow")
        mlflow.set_tag("training_performed", "false")
        mlflow.set_tag("tp_scope", "TP1-TP4")
        mlflow.set_tag("model_promoted", "false")
        audit["mlflow_run_id"] = run.info.run_id
        audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mlflow.log_artifact(str(audit_path), artifact_path="mlflow")
    return {"experiment": EXPERIMENT_NAME, "mlflow_run_id": run.info.run_id, "audit_path": str(audit_path)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--ledger", type=Path,
        default=ROOT / "reports" / "mlops" / "tp1_tp4_gold_ledger.json",
    )
    args = parser.parse_args()
    print(json.dumps(run_demo(args.ledger), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
