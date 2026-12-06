"""Run the three isolated market parsers and refresh their combined audit files."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from app.data_pipeline.parsers import consommation, entrepreneuriat, immobilier

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/processed/market_integration"


def run() -> dict:
    reports = {
        "entrepreneuriat": entrepreneuriat.parse(),
        "immobilier": immobilier.parse(),
        "consommation": consommation.parse(),
    }
    manifest = []
    for domain in reports:
        path = OUT / domain / "sha256_manifest.csv"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            manifest.extend({"domain": domain, **row} for row in csv.DictReader(stream))
    manifest_path = OUT / "sha256_manifest.csv"
    with manifest_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=["domain", "resource_id", "source_file", "sha256",
                                                     "source_url", "verified_against_download_manifest"])
        writer.writeheader()
        writer.writerows(manifest)
    gold_checks = {}
    for domain in reports:
        with (OUT / domain / "gold_candidates.csv").open(encoding="utf-8-sig", newline="") as stream:
            facts = list(csv.DictReader(stream))
        dimensions = json.loads((OUT / domain / "gold_dimensions.json").read_text(encoding="utf-8"))
        keysets = {
            "period_key": {row["period_key"] for row in dimensions["periods"]},
            "indicator_key": {row["indicator_key"] for row in dimensions["indicators"]},
            "source_key": {row["source_key"] for row in dimensions["sources"]},
            "geography_key": {row["geography_key"] for row in dimensions["geographies"]},
            "sector_key": {row["sector_key"] for row in dimensions["sectors"]},
            "category_key": {row["category_key"] for row in dimensions["categories"]},
        }
        duplicate_grains = len(facts) - len({(row["source_key"], row["grain_key"]) for row in facts})
        orphans = sum(any(row[key] and row[key] not in keysets[key] for key in keysets) for row in facts)
        gold_checks[domain] = {"facts": len(facts), "duplicate_source_grains": duplicate_grains,
                               "orphan_dimension_keys": orphans}
        if duplicate_grains or orphans:
            raise ValueError(f"Gold candidate validation failed for {domain}: {gold_checks[domain]}")
    summary = {
        "branch_expected": "feature/market-data",
        "reference_commit": "62f902353872dca5a92abfe45a4db5dcbf6f0e3f",
        "raw_resources": len(manifest),
        "raw_hashes_verified": sum(row["verified_against_download_manifest"] == "True" for row in manifest),
        "domains": {domain: {key: reports[domain][key] for key in (
            "raw_file_count", "raw_sha256_verified", "silver_rows", "gold_candidate_rows", "excluded_rows")}
            for domain in reports},
        "gold_candidate_checks": gold_checks,
        "database_load": "not performed",
        "global_gold_build": "not performed",
        "raw_files_modified": False,
    }
    (OUT / "global_quality_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
