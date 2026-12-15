"""Build the small Gold sample used by CI (tests/fixtures/gold_sample).

The sample is cut from the certified Gold snapshot (data/mlops/gold_snapshot,
DVC-tracked, not available on CI runners). It keeps:

* the 80-quarter national unemployment benchmark series (2006Q1-2025Q4);
* a deterministic slice of other HCP_Chomage rows (first rows by fact_key);
* a few rows of other domains, so domain filtering is exercised;
* only the dimension rows these facts reference.

Run from the repository root:  python scripts/ml_campaign/build_gold_sample_fixture.py
"""

import csv
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from app.ml_contract.core import GoldSnapshot  # noqa: E402

TARGET = ROOT / "tests/fixtures/gold_sample"
OTHER_HCP_ROWS = 40
OTHER_DOMAIN_ROWS = 4
OTHER_DOMAINS = ("CNSS", "Construction", "Industrie", "Tourisme")
DIMENSIONS = {
    "dim_period": ("period_key", "period_key"),
    "dim_category": ("category_key", "category_key"),
    "dim_geography": ("geography_key", "geography_key"),
    "dim_sector": ("sector_key", "sector_key"),
    "dim_indicator": ("indicator_key", "indicator_key"),
    "dim_source": ("source_key", "source_key"),
}


def read_dim(build: Path, name: str, key: str) -> tuple[list[str], dict[str, dict[str, str]]]:
    with (build / f"{name}.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        return list(reader.fieldnames or ()), {row[key]: row for row in reader}


def write_csv(path: Path, fields: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    gold = GoldSnapshot(ROOT / "data/mlops/gold_snapshot")
    build = gold.root / "build"
    _, periods = read_dim(build, "dim_period", "period_key")
    _, categories = read_dim(build, "dim_category", "category_key")
    benchmark, other_hcp, others = [], [], {domain: [] for domain in OTHER_DOMAINS}
    fields = None
    for row in gold.iter_facts():
        fields = fields or list(row)
        if row["domain"] == "HCP_Chomage":
            period = periods[row["period_key"]]
            label = categories.get(row["category_key"], {}).get("label", "")
            if (label == "Ensemble | National" and period["frequency"] == "quarterly"
                    and "tranches" in row["indicator_key"]):
                benchmark.append(row)
            else:
                other_hcp.append(row)
        elif row["domain"] in others:
            others[row["domain"]].append(row)
    if len(benchmark) != 80:
        raise ValueError(f"expected 80 benchmark rows, got {len(benchmark)}")
    keep = list(benchmark)
    keep += sorted(other_hcp, key=lambda r: r["fact_key"])[:OTHER_HCP_ROWS]
    for domain in OTHER_DOMAINS:
        keep += sorted(others[domain], key=lambda r: r["fact_key"])[:OTHER_DOMAIN_ROWS]
    keep.sort(key=lambda r: (r["domain"], r["indicator_key"], r["period_key"], r["fact_key"]))
    out = TARGET / "build"
    out.mkdir(parents=True, exist_ok=True)
    write_csv(out / "fact_observation.csv", fields, keep)
    for name, (dim_key, fact_key) in DIMENSIONS.items():
        dim_fields, rows = read_dim(build, name, dim_key)
        used = sorted({row[fact_key] for row in keep if row[fact_key]})
        write_csv(out / f"{name}.csv", dim_fields, [rows[key] for key in used if key in rows])
    digest = hashlib.sha256((out / "fact_observation.csv").read_bytes()).hexdigest()
    (TARGET / "fact_observation.sha256").write_text(digest + "\n", encoding="utf-8")
    print(f"{len(keep)} facts written to {out} (sha256 {digest})")


if __name__ == "__main__":
    main()
