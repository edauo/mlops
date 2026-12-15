"""Small file and provenance helpers used by isolated market parsers."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "data/raw/download_manifest.csv"
OUTPUT = ROOT / "data/processed/market_integration"


def read_manifest(domain: str) -> dict[str, dict[str, str]]:
    with MANIFEST.open(encoding="utf-8-sig", newline="") as stream:
        records = list(csv.DictReader(stream))
    selected = [r for r in records if r["Category"] == domain and r["Status"] == "OK"]
    result = {}
    for record in selected:
        source = Path(record["File"].replace("\\", "/"))
        result[record["ResourceID"].lower()] = {**record, "_filename": source.name}
    return result


def get_source(domain: str, record: dict[str, str]) -> Path:
    path = ROOT / "data/raw" / domain / record["_filename"]
    if not path.is_file():
        raise FileNotFoundError(f"Raw absent pour {record['ResourceID']}: {path}")
    if not record["SourceURL"].startswith("https://data.gov.ma/"):
        raise ValueError(f"Source hors data.gov.ma: {record['SourceURL']}")
    digest = sha256(path)
    if digest.upper() != record["SHA256"].upper():
        raise ValueError(f"SHA-256 différent du manifeste: {record['ResourceID']}")
    return path


@lru_cache(maxsize=512)
def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def workbook_inventory(path: Path) -> list[dict[str, Any]]:
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    output = []
    try:
        for sheet in book.worksheets:
            nonempty = sum(1 for row in sheet.iter_rows(values_only=True) for value in row if value is not None)
            output.append({"sheet": sheet.title, "rows": sheet.max_row, "columns": sheet.max_column,
                           "nonempty_cells": nonempty})
    finally:
        book.close()
    return output


def base_row(domain: str, meta: dict[str, str], path: Path, sheet: str,
             row: int, column: int, indicator: str, period: str | None, value: Any,
             unit: str | None, dimensions: dict[str, str], status: str,
             reason: str = "", measure_type: str = "flow", aggregation: str = "non_additive") -> dict[str, Any]:
    return {
        "domain": domain,
        "dataset_id": meta["DatasetID"],
        "resource_id": meta["ResourceID"].lower(),
        "source_url": meta["SourceURL"],
        "source_file": path.relative_to(ROOT).as_posix(),
        "source_sha256": sha256(path),
        "source_sheet": sheet,
        "source_row": row,
        "source_column": column,
        "source_cell": f"{sheet}!R{row}C{column}",
        "indicator_code": indicator,
        "indicator_label": indicator,
        "period": period or "",
        "frequency": "annual" if period and len(period) == 4 else "semiannual" if period and "S" in period else "",
        "value": value,
        "value_raw": str(value) if value is not None else "",
        "unit": unit or "",
        "dimensions_json": json.dumps(dimensions, ensure_ascii=False, sort_keys=True),
        "measure_type": measure_type,
        "aggregation": aggregation,
        "status": status,
        "decision_reason": reason,
    }


def write_outputs(domain: str, silver: list[dict[str, Any]], exclusions: list[dict[str, Any]],
                  inventory: list[dict[str, Any]], counts: dict[str, Any]) -> dict[str, Any]:
    out = OUTPUT / domain.lower()
    out.mkdir(parents=True, exist_ok=True)
    silver_path = out / "silver_observations.csv"
    gold_path = out / "gold_candidates.csv"
    excluded_path = out / "excluded_observations.csv"
    columns = list(silver[0]) if silver else [
        "domain", "dataset_id", "resource_id", "source_url", "source_file", "source_sha256",
        "source_sheet", "source_row", "source_column", "source_cell", "indicator_code",
        "indicator_label", "period", "frequency", "value", "value_raw", "unit",
        "dimensions_json", "measure_type", "aggregation", "status", "decision_reason"]

    def write_csv(path: Path, rows: list[dict[str, Any]], fields: list[str]) -> None:
        with path.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)

    write_csv(silver_path, silver, columns)
    # Candidate rows match gold.fact_observation columns; lineage columns are retained after them.
    gold_contract = ["fact_key", "domain", "grain_key", "period_key", "indicator_key", "source_key",
                     "geography_key", "sector_key", "category_key", "value", "value_raw", "unit",
                     "source_row", "source_locator"]
    gold_fields = gold_contract + ["status", "frequency", "indicator_label", "dimensions_json",
                                   "period",
                                   "resource_id", "dataset_id", "source_url", "source_file",
                                   "source_sha256", "source_sheet", "source_cell"]
    candidates = []
    gold_dimensions: dict[str, list[dict[str, str]]] = {
        "geographies": [], "sectors": [], "categories": [], "indicators": [], "periods": [], "sources": []}
    dimension_seen: dict[str, set[str]] = {key: set() for key in gold_dimensions}
    for row in silver:
        if row["status"] != "CANDIDATE":
            continue
        dims = json.loads(row["dimensions_json"])
        freq, raw_period = row["frequency"], row["period"]
        if re.fullmatch(r"\d{4}", raw_period):
            period_key = f"annual:{raw_period}"
            period_dim = {"period_key": period_key, "frequency": "annual",
                          "starts_on": f"{raw_period}-01-01", "ends_on": f"{raw_period}-12-31"}
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw_period) and freq in {"daily", "monthly", "quarterly"}:
            period_key = f"{freq}:{raw_period}"
            period_dim = {"period_key": period_key, "frequency": freq,
                          "starts_on": raw_period, "ends_on": raw_period}
        else:
            continue
        indicator_key = f"{row['domain']}:{row['indicator_code']}"
        source_key = f"{row['resource_id']}:{row['source_sha256']}"
        geography_key = sector_key = category_key = ""
        if "province" in dims:
            geography_key = f"CRUI:province:{dims['province']}"
            item = {"geography_key": geography_key, "label": dims["province"], "level": "province", "scheme": "CRUI", "parent_key": ""}
            if geography_key not in dimension_seen["geographies"]:
                gold_dimensions["geographies"].append(item)
                dimension_seen["geographies"].add(geography_key)
        category_label = " | ".join(f"{k}={v}" for k, v in sorted(dims.items()))
        if category_label:
            category_scheme = row["domain"]
            dimension_name = " + ".join(sorted(dims))
            category_key = f"{category_scheme}:{dimension_name}:{category_label}"
            item = {"category_key": category_key, "label": category_label,
                    "dimension_name": dimension_name, "scheme": category_scheme}
            if category_key not in dimension_seen["categories"]:
                gold_dimensions["categories"].append(item)
                dimension_seen["categories"].add(category_key)
        grain = json.dumps([period_key, indicator_key, geography_key or None, sector_key or None,
                            category_key or None, row["source_row"]], ensure_ascii=False)
        fact_key = hashlib.sha256((source_key + grain).encode()).hexdigest()
        candidate = {"fact_key": fact_key, "domain": row["domain"], "grain_key": grain,
                     "period_key": period_key, "indicator_key": indicator_key, "source_key": source_key,
                     "geography_key": geography_key, "sector_key": sector_key, "category_key": category_key,
                     "value": row["value"], "value_raw": row["value_raw"], "unit": row["unit"],
                     "source_row": row["source_row"], "source_locator": row["source_cell"],
                     "status": row["status"], "frequency": freq, "indicator_label": row["indicator_label"],
                     "dimensions_json": row["dimensions_json"], "period": raw_period,
                     "resource_id": row["resource_id"],
                     "dataset_id": row["dataset_id"], "source_url": row["source_url"],
                     "source_file": row["source_file"], "source_sha256": row["source_sha256"],
                     "source_sheet": row["source_sheet"], "source_cell": row["source_cell"]}
        candidates.append(candidate)
        for key, item, identity in (
            ("periods", period_dim, period_key),
            ("indicators", {"indicator_key": indicator_key, "label": row["indicator_label"],
             "domain": row["domain"], "unit": row["unit"], "measure_type": row["measure_type"],
             "aggregation": row["aggregation"], "review_status": "CANDIDATE", "periodicity": freq,
             "base_year": None, "geography_scope": "province" if geography_key else "national",
             "population_scope": None}, indicator_key),
            ("sources", {"source_key": source_key, "dataset_id": row["dataset_id"],
             "resource_id": row["resource_id"], "source_url": row["source_url"],
             "file_path": row["source_file"], "sha256": row["source_sha256"],
             "sheet_name": row["source_sheet"]}, source_key),
        ):
            if identity not in dimension_seen[key]:
                gold_dimensions[key].append(item)
                dimension_seen[key].add(identity)
    dimensions_path = out / "gold_dimensions.json"
    dimensions_path.write_text(json.dumps(gold_dimensions, ensure_ascii=False, indent=2), encoding="utf-8")
    write_csv(gold_path, candidates, gold_fields)
    write_csv(excluded_path, exclusions,
              list(exclusions[0]) if exclusions else ["resource_id", "source_file", "source_sheet", "reason"])
    manifest_path = out / "sha256_manifest.csv"
    manifest_rows = [{"resource_id": item["resource_id"], "source_file": item["file"],
                      "sha256": item["sha256"], "source_url": item["source_url"],
                      "verified_against_download_manifest": item["sha256_verified"]} for item in inventory]
    write_csv(manifest_path, manifest_rows,
              ["resource_id", "source_file", "sha256", "source_url", "verified_against_download_manifest"])
    series: dict[tuple[str, str, str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in silver:
        series[(row["indicator_code"], row["unit"], row["frequency"], row["status"])].append(row)
    series_summary = []
    for (indicator, unit, frequency, status), rows in sorted(series.items()):
        periods = sorted({row["period"] for row in rows if row["period"]})
        dimension_names = sorted({key for row in rows for key in json.loads(row["dimensions_json"])})
        series_summary.append({"indicator": indicator, "unit": unit, "frequency": frequency,
                               "status": status, "observations": len(rows),
                               "period_start": periods[0] if periods else None,
                               "period_end": periods[-1] if periods else None,
                               "dimension_names": dimension_names,
                               "source_resources": sorted({row["resource_id"] for row in rows})})
    report = {**counts, "domain": domain, "raw_file_count": len(inventory),
              "raw_sha256_verified": sum(item["sha256_verified"] for item in inventory),
              "raw_inventory": inventory, "silver_rows": len(silver),
              "gold_candidate_rows": len(candidates), "excluded_rows": len(exclusions),
              "series_summary": series_summary,
              "outputs": {"silver": silver_path.relative_to(ROOT).as_posix(),
                          "gold_candidates": gold_path.relative_to(ROOT).as_posix(),
                          "excluded": excluded_path.relative_to(ROOT).as_posix(),
                          "sha256_manifest": manifest_path.relative_to(ROOT).as_posix(),
                          "gold_dimensions": dimensions_path.relative_to(ROOT).as_posix()}}
    (out / "quality_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report
