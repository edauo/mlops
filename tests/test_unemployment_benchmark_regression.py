"""Metrics non-regression for the unemployment benchmark (80 national quarters).

Runs the DVC stage scripts (audit, then benchmark) on the Gold sample fixture and
checks the selected models' MAE/RMSE against the figures recorded in
docs/benchmark_pilote_chomage.md, which are rounded to three decimals.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests/fixtures/gold_sample"
REPORT = ROOT / "docs/benchmark_pilote_chomage.md"
MODELS = {"Naïf": "naive", "SARIMA": "sarima", "Ridge": "ridge"}
TOLERANCE = 0.0005  # half a unit of the third decimal the report keeps


def recorded_metrics() -> dict[str, dict[str, float]]:
    """Parse the 'Modèle | MAE validation | MAE test | RMSE test' table."""
    recorded = {}
    for line in REPORT.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells and cells[0] in MODELS and len(cells) >= 4:
            numbers = [float(cell.replace(",", ".")) for cell in cells[1:4]]
            recorded[MODELS[cells[0]]] = dict(zip(("validation_mae", "test_mae", "test_rmse"), numbers))
    return recorded


@pytest.fixture(scope="module")
def benchmark(tmp_path_factory) -> dict[str, dict]:
    out = tmp_path_factory.mktemp("unemployment-vertical")
    env = os.environ | {
        "MEI_GOLD_SNAPSHOT_DIR": str(SAMPLE),
        "MEI_GOLD_SNAPSHOT_SHA256": (SAMPLE / "fact_observation.sha256").read_text().strip(),
        "MEI_UNEMPLOYMENT_VERTICAL_DIR": str(out),
        "MPLBACKEND": "Agg",
        "MLFLOW_DISABLE_AGENT_HINT": "1",
    }
    for script in ("audit_unemployment_vertical.py", "benchmark_unemployment_vertical.py"):
        subprocess.run([sys.executable, str(ROOT / "scripts/ml_campaign" / script)], cwd=ROOT,
                       env=env, check=True, capture_output=True, timeout=600)
    payload = json.loads((out / "benchmark.json").read_text(encoding="utf-8"))
    return {row["model"]: row for row in payload["results"]}


def test_recorded_report_has_the_three_benchmark_models():
    recorded = recorded_metrics()
    assert set(recorded) == {"naive", "sarima", "ridge"}
    assert recorded["naive"]["validation_mae"] == 0.615


def test_benchmark_metrics_match_recorded_report(benchmark):
    for model, expected in recorded_metrics().items():
        result = benchmark[model]
        actual = {"validation_mae": result["validation_mae"], "test_mae": result["test"]["mae"],
                  "test_rmse": result["test"]["rmse"]}
        for metric, value in expected.items():
            assert actual[metric] == pytest.approx(value, abs=TOLERANCE), (model, metric)


def test_benchmark_keeps_selected_parameters_and_protocol(benchmark):
    assert benchmark["naive"]["params"] == {}
    assert benchmark["sarima"]["params"] == {"order": [1, 0, 0], "seasonal_order": [1, 0, 0, 4]}
    assert benchmark["ridge"]["params"] == {"lags": 8, "alpha": 10.0}
    # Ridge and SARIMA beat the naive baseline on test but not on validation.
    assert benchmark["naive"]["validation_mae"] < benchmark["sarima"]["validation_mae"]
    assert benchmark["ridge"]["test"]["mae"] < benchmark["naive"]["test"]["mae"]
