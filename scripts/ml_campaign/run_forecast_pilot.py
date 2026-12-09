"""CPU-only rolling-origin pilot for the certified time-series sample."""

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
from sklearn.linear_model import Ridge
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from statsmodels.tsa.statespace.sarimax import SARIMAX
from statsmodels.tools.sm_exceptions import ConvergenceWarning


TASKS = {
    "inflation": {"worktree": "work-ml-inflation", "sample": "data/ml/inflation/pilot/sample.csv", "horizons": [1, 3, 6], "season": 12, "holdout": 12, "initial": 56, "models": ["naive", "seasonal_naive", "ets", "sarima", "ridge"], "target": "cpi_yoy"},
    "unemployment": {"worktree": "work-ml-unemployment", "sample": "data/ml/unemployment/pilot/sample.csv", "horizons": [1, 4], "season": 4, "holdout": 12, "initial": 56, "models": ["naive", "seasonal_naive", "ets", "sarima", "ridge"], "target": "unemployment_rate"},
    "credit": {"worktree": "work-ml-credit", "sample": "data/ml/credit/pilot/sample.csv", "horizons": [1, 4], "season": 4, "holdout": 8, "initial": 44, "models": ["naive", "seasonal_naive", "ets", "sarima", "ridge"], "target": "certified_credit_outstanding"},
    "gdp": {"worktree": "work-ml-gdp", "sample": "data/ml/gdp/pilot/sample.csv", "horizons": [1, 4], "season": 4, "holdout": 8, "initial": 34, "models": ["naive", "seasonal_naive", "ets", "sarima"], "target": "gdp_chain_volume_cvs"},
}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def metrics(actual: np.ndarray, predicted: np.ndarray, train: np.ndarray, season: int) -> dict[str, float | None]:
    errors = actual - predicted
    scale_diffs = np.abs(train[season:] - train[:-season]) if len(train) > season else np.asarray([])
    scale = float(scale_diffs.mean()) if len(scale_diffs) else 0.0
    return {
        "mae": float(np.mean(np.abs(errors))),
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "mase": float(np.mean(np.abs(errors)) / scale) if scale > 0 else None,
    }


def ridge_forecast(train: np.ndarray, horizon: int, lags: int, alpha: float) -> list[float]:
    if len(train) <= lags + 3:
        raise ValueError("not enough rows for Ridge lag matrix")
    x = np.asarray([train[i - lags:i] for i in range(lags, len(train))])
    y = train[lags:]
    model = Ridge(alpha=alpha)
    model.fit(x, y)
    history = list(map(float, train))
    out = []
    for _ in range(horizon):
        prediction = float(model.predict(np.asarray(history[-lags:]).reshape(1, -1))[0])
        out.append(prediction)
        history.append(prediction)
    return out


def forecast(name: str, params: dict[str, object], train: np.ndarray, horizon: int, season: int) -> list[float]:
    if name == "naive":
        return [float(train[-1])] * horizon
    if name == "seasonal_naive":
        if len(train) < season:
            raise ValueError("not enough history for seasonal naive")
        return [float(train[-season + (step % season)]) for step in range(horizon)]
    if name == "ridge":
        return ridge_forecast(train, horizon, int(params["lags"]), float(params["alpha"]))
    if name == "ets":
        trend = params["trend"]
        fit = ExponentialSmoothing(
            train,
            trend=trend,
            damped_trend=bool(params["damped"]) if trend else False,
            initialization_method="estimated",
        ).fit(optimized=True)
        return list(map(float, fit.forecast(horizon)))
    if name == "sarima":
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ConvergenceWarning)
            fit = SARIMAX(
                train,
                order=tuple(params["order"]),
                seasonal_order=tuple(params["seasonal_order"]),
                enforce_stationarity=False,
                enforce_invertibility=False,
            ).fit(disp=False, maxiter=200)
        if any(issubclass(w.category, ConvergenceWarning) for w in caught) or not fit.mle_retvals.get("converged", True):
            raise RuntimeError("SARIMA optimizer did not converge; candidate excluded")
        return list(map(float, fit.forecast(horizon)))
    raise ValueError(f"Unsupported model: {name}")


def grid(model: str, season: int, lag_count: int) -> list[dict[str, object]]:
    if model in {"naive", "seasonal_naive"}:
        return [{}]
    if model == "ets":
        return [{"trend": None, "damped": False}, {"trend": "add", "damped": False}, {"trend": "add", "damped": True}]
    if model == "sarima":
        return [
            {"order": (1, 0, 0), "seasonal_order": (1, 0, 0, season)},
            {"order": (0, 1, 1), "seasonal_order": (0, 1, 1, season)},
        ]
    if model == "ridge":
        return [{"lags": lag_count, "alpha": alpha} for alpha in (0.1, 1.0, 10.0)]
    raise ValueError(model)


def validation_origins(length: int, holdout: int, initial: int, horizon: int) -> list[int]:
    pool_end = length - holdout
    start = min(initial, pool_end - horizon)
    if start < max(12, horizon * 2):
        raise ValueError(f"Insufficient pre-test history: n={length}, holdout={holdout}, initial={initial}, horizon={horizon}")
    origins = list(range(start, pool_end - horizon + 1, horizon))
    return origins[-4:]


def load_series(rows: list[dict[str, str]], domain: str) -> dict[str, tuple[dict[str, str], np.ndarray, list[str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        grouped.setdefault(row["series_id"], []).append(row)
    result = {}
    for sid, series_rows in grouped.items():
        series_rows.sort(key=lambda row: row["period_start"])
        values = np.asarray([float(row["value"]) for row in series_rows], dtype=float)
        labels = [row["period_key"] for row in series_rows]
        if domain == "inflation":
            values = (values[12:] / values[:-12] - 1.0) * 100.0
            labels = labels[12:]
        result[sid] = (series_rows[0], values, labels)
    return result


def dvc_pointer_sha256(worktree: Path) -> str:
    dvc_file = worktree / "data" / "ml" / worktree.name.removeprefix("work-ml-") / "pilot.dvc"
    if not dvc_file.exists():
        return "missing"
    return hashlib.sha256(dvc_file.read_bytes()).hexdigest()


def run_domain(workspace: Path, domain: str) -> dict[str, object]:
    cfg = TASKS[domain]
    worktree = workspace / cfg["worktree"]
    sample = worktree / cfg["sample"]
    rows = read_rows(sample)
    dataset_hash = hashlib.sha256(sample.read_bytes()).hexdigest()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=worktree, text=True).strip()
    branch = subprocess.check_output(["git", "branch", "--show-current"], cwd=worktree, text=True).strip()
    machine = os.environ.get("COMPUTERNAME", "unknown-machine")
    series_map = load_series(rows, domain)
    frequency = rows[0]["frequency"]
    horizon_tag = "-".join(map(str, cfg["horizons"]))
    experiment_name = f"beyond-numbers/{domain}/{cfg['target']}/{frequency}/h{horizon_tag}/{branch.replace('/', '-')}"

    mlflow_dir = worktree / "work" / f"ml-{domain}" / "mlflow"
    mlflow_dir.mkdir(parents=True, exist_ok=True)
    db = (mlflow_dir / "pilot_final.sqlite3").resolve().as_posix()
    tracking_uri = f"sqlite:///{db}"
    artifact_root = worktree / "work" / f"ml-{domain}" / "artifacts" / "mlflow" / "final"
    artifact_root.mkdir(parents=True, exist_ok=True)
    client = MlflowClient(tracking_uri=tracking_uri)
    if client.get_experiment_by_name(experiment_name) is None:
        client.create_experiment(experiment_name, artifact_location=artifact_root.resolve().as_uri())
    mlflow.set_tracking_uri(tracking_uri)
    mlflow.set_experiment(experiment_name)
    runner_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=Path(__file__).resolve().parents[2], text=True).strip()

    results = []
    predictions = []
    candidate_failures = []
    for sid, (meta, y, period_labels) in series_map.items():
        if len(y) <= cfg["holdout"] + max(cfg["horizons"]):
            raise ValueError(f"Series too short after target transform: {sid}")
        holdout = int(cfg["holdout"])
        test_start = len(y) - holdout
        test_train = y[:test_start]
        season = int(cfg["season"])
        lag_count = min(max(season, 12 if domain == "inflation" else season * 2), max(4, len(test_train) // 3))
        for horizon in cfg["horizons"]:
            origins = validation_origins(len(y), holdout, int(cfg["initial"]), int(horizon))
            model_summaries = []
            for model_name in cfg["models"]:
                candidates = []
                for params in grid(model_name, season, lag_count):
                    fold_metrics = []
                    for origin in origins:
                        try:
                            pred = np.asarray(forecast(model_name, params, y[:origin], horizon, season), dtype=float)
                            fold_metrics.append(metrics(y[origin:origin + horizon], pred, y[:origin], season))
                        except Exception as error:
                            candidate_failures.append({"series_id": sid, "model": model_name, "horizon": horizon, "origin": period_labels[origin], "params": params, "error": str(error)})
                            fold_metrics = []
                            break
                    if fold_metrics:
                        mean_mae = float(np.mean([m["mae"] for m in fold_metrics]))
                        candidates.append((mean_mae, params, fold_metrics))
                if not candidates:
                    continue
                candidates.sort(key=lambda item: item[0])
                _, best_params, fold_metrics = candidates[0]
                try:
                    final_forecast = np.asarray(forecast(model_name, best_params, test_train, horizon, season), dtype=float)
                except Exception as error:
                    candidate_failures.append({"series_id": sid, "model": model_name, "horizon": horizon, "origin": period_labels[test_start], "params": best_params, "error": str(error)})
                    continue
                actual = y[test_start:test_start + horizon]
                final_metrics = metrics(actual, final_forecast, test_train, season)
                validation_mean = {key: float(np.mean([m[key] for m in fold_metrics if m[key] is not None])) if any(m[key] is not None for m in fold_metrics) else None for key in ("mae", "rmse", "mase")}
                item = {
                    "domain": domain,
                    "series_id": sid,
                    "indicator": meta["indicator_label"],
                    "category": meta["category_label"],
                    "frequency": meta["frequency"],
                    "unit": "% YoY" if domain == "inflation" else meta["unit"],
                    "model": model_name,
                    "horizon": int(horizon),
                    "best_params": best_params,
                    "validation_folds": len(fold_metrics),
                    "validation": validation_mean,
                    "test": final_metrics,
                    "train_start": period_labels[0],
                    "train_end": period_labels[test_start - 1],
                    "test_start": period_labels[test_start],
                    "test_end": period_labels[test_start + horizon - 1],
                    "test_prediction": list(map(float, final_forecast)),
                    "test_actual": list(map(float, actual)),
                }
                model_summaries.append(item)
                results.append(item)
                predictions.append({"series_id": sid, "model": model_name, "horizon": horizon, "origin": period_labels[test_start - 1], "periods": item["test_end"], "actual": item["test_actual"], "prediction": item["test_prediction"]})

                with mlflow.start_run(run_name=f"{sid[:10]}-{model_name}-h{horizon}"):
                    mlflow.log_params({
                        "domain": domain, "target": cfg["target"], "series_id": sid,
                        "model": model_name, "horizon": horizon, "season": season,
                        "git_commit": commit, "branch": branch, "dvc_version": dvc.__version__,
                        "dvc_pointer_sha256": dvc_pointer_sha256(worktree),
                        "runner_commit": runner_commit,
                        "dataset_sha256": dataset_hash, "seed": 20261208,
                        "machine_id": machine, "train_period_start": item["train_start"],
                        "train_period_end": item["train_end"], "test_period_start": item["test_start"],
                        "test_period_end": item["test_end"], "hyperparameters": json.dumps(best_params, sort_keys=True),
                    })
                    mlflow.log_metrics({f"validation_{key}": value for key, value in validation_mean.items() if value is not None})
                    mlflow.log_metrics({f"test_{key}": value for key, value in final_metrics.items() if value is not None})
                    mlflow.set_tags({"runner_commit": runner_commit, "pilot": "true", "no_promotion": "true"})
                    mlflow.log_dict(item, "evaluation.json")

    # The champion is selected from validation only; test metrics are reported, never used for selection.
    by_case: dict[tuple[str, int], list[dict[str, object]]] = {}
    for item in results:
        by_case.setdefault((str(item["series_id"]), int(item["horizon"])), []).append(item)
    for items in by_case.values():
        items.sort(key=lambda item: float(item["validation"]["mae"]))
        items[0]["validation_champion"] = True
        for item in items[1:]:
            item["validation_champion"] = False

    report = {
        "domain": domain,
        "target": cfg["target"],
        "experiment": experiment_name,
        "git_commit": commit,
        "runner_commit": runner_commit,
        "branch": branch,
        "dvc_version": dvc.__version__,
        "dvc_pointer_sha256": dvc_pointer_sha256(worktree),
        "gold_sha256": rows[0]["gold_sha256"],
        "dataset_sha256": dataset_hash,
        "machine_id": machine,
        "protocol": "CPU, expanding-window rolling-origin validation; hyperparameters selected on validation folds; fixed final chronological holdout scored once; no random split.",
        "no_final_promotion": "Pilot results do not establish a production champion; the held-out test is reported for diagnostic review only.",
        "candidate_failures": candidate_failures,
        "results": results,
    }
    output = worktree / "reports" / "ml" / domain / "pilot"
    output.mkdir(parents=True, exist_ok=True)
    (output / "forecast_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output / "predictions.jsonl").open("w", encoding="utf-8", newline="\n") as stream:
        for row in predictions:
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"domain": domain, "series": len(series_map), "runs": len(results), "report": str(output / "forecast_report.json"), "experiment": experiment_name}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace-root", type=Path, required=True)
    parser.add_argument("--domains", nargs="+", choices=sorted(TASKS), default=list(TASKS))
    args = parser.parse_args()
    workspace = args.workspace_root.resolve()
    for domain in args.domains:
        print(json.dumps(run_domain(workspace, domain), ensure_ascii=False))


if __name__ == "__main__":
    main()
