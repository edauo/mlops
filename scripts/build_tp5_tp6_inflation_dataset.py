"""Build a real, Gold-derived inflation AutoML demo table; no model is fitted."""

import csv
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.ml_contract import GOLD_FACT_SHA256, GoldSnapshot, series_id
from app.ml_contract.core import sha256_file, validate_calendar


GOLD = ROOT / "data" / "mlops" / "gold_snapshot"
OUTPUT = ROOT / "data" / "ml" / "automl"
INDICATOR_PREFIX = "HCP_Inflation:Indice des prix"
CATEGORY_SUFFIX = "National | (GR) GENERAL"


def build_dataset() -> dict:
    snapshot = GoldSnapshot(GOLD)
    cpi: dict[str, float] = {}
    source_keys: set[str] = set()
    indicator_names: set[str] = set()
    category_names: set[str] = set()
    for row in snapshot.iter_facts():
        indicator, category = row["indicator_key"], row["category_key"]
        if (INDICATOR_PREFIX in indicator and category.endswith(CATEGORY_SUFFIX)
                and row["period_key"].startswith("monthly:")):
            period = row["period_key"].removeprefix("monthly:")
            if period in cpi:
                raise ValueError(f"Duplicate national CPI period in certified Gold: {period}")
            cpi[period] = float(row["value"])
            source_keys.add(row["source_key"])
            indicator_names.add(indicator)
            category_names.add(category)
    periods = sorted(cpi)
    validate_calendar(periods, "monthly")
    if len(source_keys) != 1 or len(indicator_names) != 1 or len(category_names) != 1:
        raise ValueError("Expected one certified national CPI definition/source")

    yoy: dict[str, float] = {}
    for index in range(12, len(periods)):
        current, prior = periods[index], periods[index - 12]
        yoy[current] = 100.0 * (cpi[current] / cpi[prior] - 1.0)
    rows = []
    for index, period in enumerate(periods):
        if period not in yoy or index < 24:
            continue
        rows.append({
            "period": period,
            "target_yoy_percent": f"{yoy[period]:.10f}",
            "lag_1": f"{yoy[periods[index - 1]]:.10f}",
            "lag_3": f"{yoy[periods[index - 3]]:.10f}",
            "lag_6": f"{yoy[periods[index - 6]]:.10f}",
            "lag_12": f"{yoy[periods[index - 12]]:.10f}",
        })
    if len(rows) < 30:
        raise ValueError(f"Insufficient history for a chronological demo: {len(rows)} rows")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    dataset = OUTPUT / "inflation_national_yoy.csv"
    columns = ["period", "target_yoy_percent", "lag_1", "lag_3", "lag_6", "lag_12"]
    with dataset.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    semantic_series = series_id({
        "indicator": next(iter(indicator_names)), "frequency": "monthly", "unit": "percent_yoy",
        "geography": "National", "category": CATEGORY_SUFFIX, "base": "2017",
        "seasonal_adjustment": "not_seasonally_adjusted", "semantic_type": "rate_of_change",
        "source_definition": next(iter(source_keys)),
    })
    manifest = {
        "schema_version": "1.0", "source_provider": "data.gov.ma",
        "gold_commit": "89e9ba294ccd5c15c5065270afea4639dc33b0de",
        "gold_sha256": GOLD_FACT_SHA256, "dataset_sha256": sha256_file(dataset),
        "series_id": semantic_series, "indicator_definition": next(iter(indicator_names)),
        "source_definition": next(iter(source_keys)), "frequency": "monthly",
        "target_column": "target_yoy_percent", "period_column": "period",
        "feature_columns": ["lag_1", "lag_3", "lag_6", "lag_12"],
        "target_definition": "100 * (CPI_t / CPI_t-12 - 1)",
        "feature_policy": "lags of target only, available before the target period; no future predictors",
        "rows": len(rows), "period_start": rows[0]["period"], "period_end": rows[-1]["period"],
        "training_performed": False,
    }
    (OUTPUT / "inflation_national_yoy.manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    print(json.dumps(build_dataset(), ensure_ascii=False, indent=2))
