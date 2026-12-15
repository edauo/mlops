"""Data tests for the Gold fact tables and the 80-quarter unemployment series.

The sample snapshot (tests/fixtures/gold_sample) is always checked, so these run
on CI. The certified snapshot (data/mlops/gold_snapshot, DVC-tracked) is checked
when it is present locally.
"""

import csv
import json
import math
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

from app.ml_contract.core import FACT_COLUMNS, GoldSnapshot

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "tests/fixtures/gold_sample"
CERTIFIED = ROOT / "data/mlops/gold_snapshot"
DIM_COLUMNS = {
    "dim_period": ["period_key", "frequency", "starts_on", "ends_on"],
    "dim_category": ["category_key", "label", "dimension_name", "scheme"],
    "dim_geography": ["geography_key", "label", "level", "scheme"],
    "dim_sector": ["sector_key", "label", "scheme"],
    "dim_indicator": [
        "indicator_key", "label", "domain", "unit", "definition", "measure_type", "aggregation",
        "review_status", "periodicity", "base_year", "geography_scope", "population_scope",
    ],
    "dim_source": [
        "source_key", "dataset_id", "resource_id", "source_url", "file_path", "sha256", "sheet_name",
    ],
}
FACT_TO_DIM = {
    "period_key": "dim_period", "indicator_key": "dim_indicator", "source_key": "dim_source",
    "geography_key": "dim_geography", "sector_key": "dim_sector", "category_key": "dim_category",
}
GOLD_DOMAINS = {
    "Agriculture", "Assurances", "CNSS", "CNSS_AMO", "CNSS_Prestations", "Commerce_Exterieur",
    "Consommation", "Construction", "Demographie", "Energie", "Entrepreneuriat", "Financement",
    "Finances_Publiques", "HCP_Chomage", "HCP_Inflation", "HCP_PIB", "Industrie", "Numerique",
    "Tourisme", "Transport_Logistique",
}
PERCENT_UNITS = {"%", "POURCENTAGE"}
BENCHMARK_QUARTERS = [date(year, month, 1) for year in range(2006, 2026) for month in (1, 4, 7, 10)]


def sample_snapshot() -> GoldSnapshot:
    expected = (SAMPLE / "fact_observation.sha256").read_text(encoding="utf-8").strip()
    return GoldSnapshot(SAMPLE, expected)


def read_dim(snapshot: GoldSnapshot, name: str) -> tuple[list[str], list[dict[str, str]]]:
    with (snapshot.root / "build" / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return list(reader.fieldnames or ()), list(reader)


def check_facts(snapshot: GoldSnapshot) -> tuple[list[dict[str, str]], dict[str, dict]]:
    """Schema, keys, referential integrity and value checks shared by both snapshots."""
    dims = {}
    for name, columns in DIM_COLUMNS.items():
        fields, rows = read_dim(snapshot, name)
        assert fields == columns, name
        keys = [row[columns[0]] for row in rows]
        assert len(keys) == len(set(keys)), f"duplicate keys in {name}"
        dims[name] = {row[columns[0]]: row for row in rows}
    facts = list(snapshot.iter_facts())  # iter_facts enforces FACT_COLUMNS, value and unit
    assert facts and tuple(facts[0]) == FACT_COLUMNS
    assert len({row["fact_key"] for row in facts}) == len(facts)
    assert len({row["grain_key"] for row in facts}) == len(facts)
    for row in facts:
        assert row["domain"] in GOLD_DOMAINS, row["domain"]
        value = float(row["value"])
        assert math.isfinite(value), row["fact_key"]
        for column, dim in FACT_TO_DIM.items():
            if column in ("period_key", "indicator_key", "source_key"):
                assert row[column], (row["fact_key"], column)
            if row[column]:
                assert row[column] in dims[dim], (row["fact_key"], column, row[column])
        if row["domain"] == "HCP_Chomage" and row["unit"] in PERCENT_UNITS:
            assert 0 <= value <= 100, (row["fact_key"], value)
        if row["unit"] == "Indice":
            assert value > 0, (row["fact_key"], value)
    periods = dims["dim_period"]
    for period in periods.values():
        assert date.fromisoformat(period["starts_on"]) <= date.fromisoformat(period["ends_on"])
    return facts, dims


def benchmark_series(facts: list[dict[str, str]], dims: dict[str, dict]) -> list[dict[str, str]]:
    """Same selection as scripts/ml_campaign/audit_unemployment_vertical.py."""
    rows = []
    for row in facts:
        if row["domain"] != "HCP_Chomage":
            continue
        period = dims["dim_period"][row["period_key"]]
        category = dims["dim_category"].get(row["category_key"], {}).get("label", "")
        if (category == "Ensemble | National" and period["frequency"] == "quarterly"
                and "tranches" in row["indicator_key"]):
            rows.append(row | {"starts_on": period["starts_on"], "ends_on": period["ends_on"]})
    return sorted(rows, key=lambda row: row["starts_on"])


def check_benchmark_series(rows: list[dict[str, str]]) -> None:
    assert len(rows) == 80
    assert [date.fromisoformat(row["starts_on"]) for row in rows] == BENCHMARK_QUARTERS
    assert len({row["indicator_key"] for row in rows}) == 1
    assert {row["unit"] for row in rows} == {"%"}
    for row in rows:
        start, end = date.fromisoformat(row["starts_on"]), date.fromisoformat(row["ends_on"])
        assert end.year == start.year and end.month == start.month + 2, row["period_key"]
    values = [float(row["value"]) for row in rows]
    # National unemployment rate 2006-2025 ranged 7.8-13.7 %; the band catches unit or row mix-ups.
    assert 5 <= min(values) and max(values) <= 20
    assert max(abs(b - a) for a, b in zip(values, values[1:])) < 3


def test_sample_gold_schema_keys_and_values():
    facts, dims = check_facts(sample_snapshot())
    domains = Counter(row["domain"] for row in facts)
    assert len(facts) == 136
    assert domains["HCP_Chomage"] == 120
    assert set(domains) == {"HCP_Chomage", "CNSS", "Construction", "Industrie", "Tourisme"}


def test_sample_unemployment_benchmark_series_has_80_contiguous_quarters():
    facts, dims = check_facts(sample_snapshot())
    check_benchmark_series(benchmark_series(facts, dims))


def test_sample_hash_mismatch_is_rejected():
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        GoldSnapshot(SAMPLE, "0" * 64)


@pytest.mark.requires_local_data("data/mlops/gold_snapshot/build/fact_observation.csv")
def test_certified_gold_snapshot_volumes_schema_and_ranges():
    snapshot = GoldSnapshot(CERTIFIED)
    report = json.loads((CERTIFIED / "build/build_report.json").read_text(encoding="utf-8"))
    facts, dims = check_facts(snapshot)
    assert len(facts) == report["published_facts"] == 833471
    domains = Counter(row["domain"] for row in facts)
    assert set(domains) == GOLD_DOMAINS
    for domain, coverage in report["coverage"].items():
        assert domains.get(domain, 0) == coverage["published_facts"], domain
    assert len(dims["dim_indicator"]) == report["dimensions"]["indicators"]
    assert len(dims["dim_period"]) == report["dimensions"]["periods"]
    assert len(dims["dim_geography"]) == report["dimensions"]["geographies"]
    assert len(dims["dim_sector"]) == report["dimensions"]["sectors"]
    assert len(dims["dim_category"]) == report["dimensions"]["categories"]
    check_benchmark_series(benchmark_series(facts, dims))
