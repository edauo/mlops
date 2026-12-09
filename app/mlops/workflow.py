"""Prefect workflow for data checks, ML readiness gate and MLflow tracking."""

import csv
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import subprocess

import mlflow
from mlflow.tracking import MlflowClient
from prefect import flow, get_run_logger, task

from app.mlops.assessment import assess_records


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY = ROOT / "configs" / "jalon_07_ml.json"


@task(name="Vérifier le snapshot officiel", retries=2, retry_delay_seconds=2)
def read_and_validate(snapshot: Path, policy_path: Path) -> tuple[list[dict], dict]:
    with snapshot.open(encoding="utf-8-sig", newline="") as stream:
        records = list(csv.DictReader(stream))
    if not records:
        raise ValueError("Snapshot vide.")
    policy = json.loads(policy_path.read_text(encoding="utf-8"))
    # Full source and observation validation occurs before any suitability conclusion.
    report = assess_records(records, policy)
    return records, report


@task(name="Écrire le rapport de faisabilité")
def write_report(report: dict, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output


@task(name="Tracer l'expérience de faisabilité MLflow", retries=2, retry_delay_seconds=2)
def track_assessment(report: dict, report_path: Path, snapshot: Path, policy_path: Path) -> str:
    tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
    if not tracking_uri:
        database = (ROOT / "work" / "mlops" / "mlflow" / "mlflow.db").resolve().as_posix()
        tracking_uri = f"sqlite:///{database}"
    mlflow.set_tracking_uri(tracking_uri)
    experiment_name = "beyond-numbers/feasibility/quality-gate/feature-mlops-infrastructure"
    client = MlflowClient(tracking_uri=tracking_uri)
    experiment = client.get_experiment_by_name(experiment_name)
    if experiment is None:
        artifact_location = (ROOT / "work" / "mlops" / "artifacts" / "feasibility").resolve().as_uri()
        experiment_id = client.create_experiment(experiment_name, artifact_location=artifact_location)
    else:
        experiment_id = experiment.experiment_id
    mlflow.set_experiment(experiment_id=experiment_id)
    code_hashes = {
        module: hashlib.sha256((ROOT / "app" / "mlops" / module).read_bytes()).hexdigest()
        for module in ("assessment.py", "workflow.py", "snapshot.py", "cli.py")
    }
    policy_hash = hashlib.sha256(policy_path.read_bytes()).hexdigest()
    snapshot_hash = hashlib.sha256(snapshot.read_bytes()).hexdigest()
    lock_path = ROOT / "requirements-win-py314.lock"
    lock_hash = hashlib.sha256(lock_path.read_bytes()).hexdigest() if lock_path.exists() else "not_available"
    try:
        git_commit = subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
        git_branch = subprocess.check_output(
            ["git", "branch", "--show-current"], cwd=ROOT, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        git_commit, git_branch = "unknown", "unknown"
    machine_id = hashlib.sha256(
        f"{platform.node()}|{platform.machine()}".encode("utf-8")
    ).hexdigest()[:16]
    with mlflow.start_run(run_name="gate-no-go" if report["decision"] == "NO_GO_MODEL_TRAINING" else "gate-candidate") as run:
        mlflow.log_param("decision", report["decision"])
        mlflow.log_param("indicator_count", report["data"]["indicator_count"])
        mlflow.log_param("max_periods_per_series", report["data"]["max_periods_per_series"])
        mlflow.log_param("dataset_versions", ",".join(report["data"]["dataset_versions"]))
        mlflow.log_param("source_hosts", ",".join(report["data"]["source_hosts"]))
        for module, digest in code_hashes.items():
            mlflow.log_param(f"sha256_{module}", digest)
        mlflow.log_param("policy_sha256", policy_hash)
        mlflow.log_param("snapshot_sha256", snapshot_hash)
        mlflow.log_param("dataset_sha256", snapshot_hash)
        mlflow.log_param("git_commit", git_commit)
        mlflow.log_param("git_branch", git_branch)
        mlflow.log_param("dvc_version", importlib.metadata.version("dvc"))
        mlflow.log_param("train_periods", "not_applicable_assessment_only")
        mlflow.log_param("test_periods", "not_applicable_assessment_only")
        mlflow.log_param("dependency_lock_sha256", lock_hash)
        mlflow.log_param("machine_id", machine_id)
        mlflow.log_param("cpu", platform.processor() or platform.machine())
        mlflow.log_param("python_version", platform.python_version())
        mlflow.log_param("mlflow_version", mlflow.__version__)
        mlflow.log_param("prefect_version", importlib.metadata.version("prefect"))
        mlflow.log_param("dvc_version", importlib.metadata.version("dvc"))
        mlflow.log_metric("rows", report["data"]["rows"])
        mlflow.log_metric("unusable_rows", report["data"]["unusable_rows"])
        mlflow.log_metric("max_periods_per_series", report["data"]["max_periods_per_series"])
        mlflow.set_tag("model_candidate", "none")
        mlflow.set_tag("model_promoted", "false")
        mlflow.set_tag("application_state", report["application_state"])
        mlflow.log_artifact(str(report_path), artifact_path="feasibility")
        mlflow.log_dict(report, "feasibility/assessment.json")
        return run.info.run_id


@flow(name="Beyond Numbers - Gate ML and MLOps", log_prints=True)
def assessment_flow(
    snapshot: Path = ROOT / "data" / "mlops" / "observations.csv",
    output: Path = ROOT / "outputs" / "mlops" / "assessment.json",
    policy_path: Path = DEFAULT_POLICY,
) -> dict:
    logger = get_run_logger()
    records, report = read_and_validate(snapshot, policy_path)
    path = write_report(report, output)
    run_id = track_assessment(report, path, snapshot, policy_path)
    logger.info("Faisabilité=%s lignes=%d MLflow_run=%s", report["decision"], len(records), run_id)
    return {"report": str(path), "rows": len(records), "decision": report["decision"], "mlflow_run_id": run_id}
