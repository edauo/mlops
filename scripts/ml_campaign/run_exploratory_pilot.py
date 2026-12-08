"""Unsupervised regional and unlabeled anomaly pilot with explicit limits."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import warnings
from pathlib import Path

import mlflow
import dvc
import numpy as np
from mlflow.tracking import MlflowClient
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler
from statsmodels.tsa.seasonal import STL


def rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def git_value(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()


def dvc_pointer_sha256(worktree: Path, domain: str) -> str:
    pointer = worktree / "data" / "ml" / domain / "pilot.dvc"
    return hashlib.sha256(pointer.read_bytes()).hexdigest()


def mlflow_setup(worktree: Path, experiment: str) -> None:
    task_dir = worktree / "work" / f"ml-{worktree.name.removeprefix('work-ml-')}"
    directory = task_dir / "mlflow"
    directory.mkdir(parents=True, exist_ok=True)
    tracking_uri = f"sqlite:///{(directory / 'pilot_final.sqlite3').resolve().as_posix()}"
    artifact_root = task_dir / "artifacts" / "mlflow" / "final"
    artifact_root.mkdir(parents=True, exist_ok=True)
    client = MlflowClient(tracking_uri=tracking_uri)
    if client.get_experiment_by_name(experiment) is None:
        client.create_experiment(experiment, artifact_location=artifact_root.resolve().as_uri())
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment)


def run_regions(workspace: Path, runner_commit: str) -> dict[str, object]:
    worktree = workspace / "work-ml-regions"
    sample = worktree / "data/ml/regions/pilot/sample.csv"
    sample_rows = rows(sample)
    branch = git_value(worktree, "branch", "--show-current")
    commit = git_value(worktree, "rev-parse", "HEAD")
    pointer_hash = dvc_pointer_sha256(worktree, "regions")
    units: dict[str, set[str]] = {}
    regions: set[str] = set()
    indicators: set[str] = set()
    for row in sample_rows:
        units.setdefault(row["indicator_key"], set()).add(row["unit"])
        regions.add(row["geography_key"])
        indicators.add(row["indicator_key"])
    reasons = []
    if len(regions) != 12:
        reasons.append(f"expected 12 comparable regions, found {len(regions)}")
    if len(indicators) < 4:
        reasons.append(f"only {len(indicators)} certified common raw indicators; pilot gate requires at least 4")
    if any(unit_set != {"entreprises"} for unit_set in units.values()):
        reasons.append("regional unit consistency requires manual review")
    # In the certified rows the three unrelated CNSS quantities all carry the same unit label.
    if len(units) and {unit for values in units.values() for unit in values} == {"entreprises"}:
        reasons.append("Gold unit label 'entreprises' appears on counts and payroll; do not fit clustering until corrected/semantically resolved upstream")
    report = {
        "status": "blocked_semantic_validation" if reasons else "exploratory_only",
        "rows": len(sample_rows),
        "regions": len(regions),
        "indicators": sorted(indicators),
        "unit_values_by_indicator": {key: sorted(value) for key, value in units.items()},
        "reasons": reasons,
        "gold_sha256": sample_rows[0]["gold_sha256"] if sample_rows else None,
        "dataset_sha256": hashlib.sha256(sample.read_bytes()).hexdigest(),
        "dvc_version": dvc.__version__,
        "dvc_pointer_sha256": pointer_hash,
        "git_commit": commit,
        "branch": branch,
        "runner_commit": runner_commit,
        "methodology": "No PCA or clustering fitted because the selected regional features fail the semantic unit gate; no labels or conclusions fabricated.",
    }
    output = worktree / "reports/ml/regions/pilot"
    output.mkdir(parents=True, exist_ok=True)
    (output / "regional_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    mlflow_setup(worktree, f"beyond-numbers/regions/cnss-regional-profile/annual/2022/{branch.replace('/', '-')}" )
    with mlflow.start_run(run_name="pilot-region-semantic-gate"):
        mlflow.log_params({"git_commit": commit, "runner_commit": runner_commit, "branch": branch, "dataset_sha256": report["dataset_sha256"], "dvc_version": dvc.__version__, "dvc_pointer_sha256": pointer_hash, "regions": len(regions), "indicator_count": len(indicators), "seed": 20261208})
        mlflow.set_tags({"pilot": "true", "status": report["status"], "promotion": "blocked"})
        mlflow.log_dict(report, "regional_report.json")
    return {"domain": "regions", "status": report["status"], "regions": len(regions), "indicators": len(indicators), "reasons": reasons, "report": str(output / "regional_report.json")}


def rolling_robust_score(values: np.ndarray, window: int) -> np.ndarray:
    scores = np.full(len(values), np.nan, dtype=float)
    for index in range(window, len(values)):
        history = values[index - window:index]
        median = float(np.median(history))
        mad = float(np.median(np.abs(history - median)))
        if mad > 0:
            scores[index] = 0.6745 * (values[index] - median) / mad
    return scores


def rolling_z_score(values: np.ndarray, window: int) -> np.ndarray:
    scores = np.full(len(values), np.nan, dtype=float)
    for index in range(window, len(values)):
        history = values[index - window:index]
        deviation = float(np.std(history, ddof=1))
        if deviation > 0:
            scores[index] = (values[index] - float(np.mean(history))) / deviation
    return scores


def run_anomalies(workspace: Path, runner_commit: str) -> dict[str, object]:
    worktree = workspace / "work-ml-anomalies"
    sample = worktree / "data/ml/anomalies/pilot/sample.csv"
    sample_rows = rows(sample)
    branch = git_value(worktree, "branch", "--show-current")
    commit = git_value(worktree, "rev-parse", "HEAD")
    dataset_hash = hashlib.sha256(sample.read_bytes()).hexdigest()
    pointer_hash = dvc_pointer_sha256(worktree, "anomalies")
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in sample_rows:
        grouped.setdefault(row["series_id"], []).append(row)
    series_results = []
    alert_rows = []
    for sid, group in grouped.items():
        group.sort(key=lambda row: row["period_start"])
        values = np.asarray([float(row["value"]) for row in group], dtype=float)
        period_labels = [row["period_key"] for row in group]
        frequency = group[0]["frequency"]
        season = 12 if frequency == "monthly" else 4
        target = values
        if group[0]["domain"] == "HCP_Inflation":
            target = (values[12:] / values[:-12] - 1.0) * 100.0
            period_labels = period_labels[12:]
        window = max(8, season * 2)
        if len(target) < window + 8:
            series_results.append({"series_id": sid, "status": "insufficient_history", "rows": len(target)})
            continue

        mad_score = rolling_robust_score(target, window)
        mad_flags = np.where(np.abs(mad_score) >= 3.5)[0]
        z_score = rolling_z_score(target, window)
        z_flags = np.where(np.abs(z_score) >= 3.0)[0]

        stl_flags: list[int] = []
        with warnings.catch_warnings(record=True) as captured:
            warnings.simplefilter("always")
            stl = STL(target, period=season, robust=True).fit()
        resid = np.asarray(stl.resid, dtype=float)
        resid_center = float(np.median(resid))
        resid_mad = float(np.median(np.abs(resid - resid_center)))
        if resid_mad > 0:
            stl_score = 0.6745 * (resid - resid_center) / resid_mad
            stl_flags = list(map(int, np.where(np.abs(stl_score) >= 3.5)[0]))
        else:
            stl_score = np.full(len(target), np.nan)

        differences = np.diff(target, prepend=target[0])
        seasonal_differences = target - np.roll(target, season)
        seasonal_differences[:season] = 0.0
        features = np.column_stack([differences, seasonal_differences, np.nan_to_num(mad_score, nan=0.0)])
        cut = max(window + 4, int(len(target) * 0.8))
        scaler = StandardScaler().fit(features[:cut])
        forest = IsolationForest(n_estimators=200, contamination="auto", random_state=20261208, n_jobs=1)
        forest.fit(scaler.transform(features[:cut]))
        if_score = forest.decision_function(scaler.transform(features[cut:]))
        if_flags = [cut + index for index, score in enumerate(if_score) if score < 0]

        all_flags = sorted(set(mad_flags.tolist() + z_flags.tolist() + stl_flags + if_flags))
        for index in all_flags:
            if index >= len(period_labels):
                continue
            alert_rows.append({
                "series_id": sid,
                "period": period_labels[index],
                "value_or_target": float(target[index]),
                "mad_rolling_score": None if not np.isfinite(mad_score[index]) else float(mad_score[index]),
                "rolling_z_score": None if not np.isfinite(z_score[index]) else float(z_score[index]),
                "stl_robust_score_retrospective": None if not np.isfinite(stl_score[index]) else float(stl_score[index]),
                "isolation_forest_flag": bool(index in if_flags),
                "mad_flag": bool(index in mad_flags),
                "rolling_z_flag": bool(index in z_flags),
                "stl_flag": bool(index in stl_flags),
                "review_required": True,
            })
        series_results.append({
            "series_id": sid,
            "domain": group[0]["domain"],
            "indicator": group[0]["indicator_label"],
            "category": group[0]["category_label"],
            "frequency": frequency,
            "target_transform": "CPI YoY percent change" if group[0]["domain"] == "HCP_Inflation" else "Gold level; unchanged",
            "rows": len(target),
            "stl_robust_warnings": len(captured),
            "window": window,
            "mad_alerts": len(mad_flags),
            "rolling_z_alerts": len(z_flags),
            "stl_alerts_retrospective": len(stl_flags),
            "isolation_forest_test_alerts": len(if_flags),
            "status": "candidate_alerts_for_human_review",
        })

    report = {
        "domain": "anomalies",
        "status": "exploratory_unlabeled",
        "git_commit": commit,
        "branch": branch,
        "runner_commit": runner_commit,
        "gold_sha256": sample_rows[0]["gold_sha256"] if sample_rows else None,
        "dataset_sha256": dataset_hash,
        "dvc_version": dvc.__version__,
        "dvc_pointer_sha256": pointer_hash,
        "seed": 20261208,
        "protocol": "Rolling MAD/z-score use past-only windows; Isolation Forest is fitted on first 80% and scored on the last 20%; robust STL is retrospective.",
        "limits": ["No anomaly labels exist; precision, recall, F1 and supervised claims are not calculated.", "All candidate alerts require human review for real shocks, publication changes and methodology breaks.", "Scores are exploratory and are not a promotion metric."],
        "series": series_results,
        "alerts": alert_rows,
    }
    output = worktree / "reports/ml/anomalies/pilot"
    output.mkdir(parents=True, exist_ok=True)
    (output / "anomaly_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "candidate_alerts.csv").open("w", encoding="utf-8", newline="") as stream:
        fieldnames = list(alert_rows[0]) if alert_rows else ["series_id", "period", "value_or_target", "review_required"]
        writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(alert_rows)
    mlflow_setup(worktree, f"beyond-numbers/anomalies/unlabeled-timeseries/mixed/{branch.replace('/', '-')}" )
    for result in series_results:
        with mlflow.start_run(run_name=f"pilot-anomaly-{str(result['series_id'])[:10]}"):
            mlflow.log_params({"series_id": result["series_id"], "git_commit": commit, "runner_commit": runner_commit, "branch": branch, "dataset_sha256": dataset_hash, "dvc_version": dvc.__version__, "dvc_pointer_sha256": pointer_hash, "seed": 20261208, "window": result.get("window", 0)})
            mlflow.set_tags({"pilot": "true", "labels": "none", "promotion": "not_applicable"})
            mlflow.log_metrics({key: float(result[key]) for key in ("mad_alerts", "rolling_z_alerts", "stl_alerts_retrospective", "isolation_forest_test_alerts") if key in result})
            mlflow.log_dict(result, "series_assessment.json")
    return {"domain": "anomalies", "series": len(series_results), "candidate_alerts": len(alert_rows), "report": str(output / "anomaly_report.json")}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace-root", type=Path, required=True)
    parser.add_argument("--only", choices=("all", "regions", "anomalies"), default="all")
    args = parser.parse_args()
    workspace = args.workspace_root.resolve()
    runner_root = Path(__file__).resolve().parents[2]
    runner_commit = git_value(runner_root, "rev-parse", "HEAD")
    if args.only in {"all", "regions"}:
        print(json.dumps(run_regions(workspace, runner_commit), ensure_ascii=False))
    if args.only in {"all", "anomalies"}:
        print(json.dumps(run_anomalies(workspace, runner_commit), ensure_ascii=False))


if __name__ == "__main__":
    main()
