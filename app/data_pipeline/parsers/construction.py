"""Build isolated Construction Silver and Gold-candidate artifacts from official Raw."""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

from app.data_pipeline.parsers.construction_common import RAW, ROOT, source_catalog, source_for
from app.data_pipeline.parsers.construction_cost_indices import parse_cost_index_files
from app.data_pipeline.parsers.construction_indicators import parse_indicator_files
from app.data_pipeline.parsers.construction_materials import parse_material_workbooks

OUT = ROOT / "data/processed/construction_integration"
VERSION = "2026-12-06-v1"
PERIOD_RE = re.compile(r"^(?:19|20)\d{2}$")
GOLD_DIMENSIONS = (
    "region", "locality", "agglomeration", "building_type", "standing", "trade", "activity",
    "product", "variety", "weighting_scheme",
)


def _rows_to_gzip(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0]) if rows else []
    temp = path.with_suffix(path.suffix + ".tmp")
    with temp.open("wb") as raw_stream:
        with gzip.GzipFile(fileobj=raw_stream, mode="wb", mtime=0) as zipped:
            import io
            text_stream = io.TextIOWrapper(zipped, encoding="utf-8", newline="")
            writer = csv.DictWriter(text_stream, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
            text_stream.flush()
            text_stream.detach()
    temp.replace(path)


def _json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    temp.replace(path)


def _candidate_key(row: dict) -> tuple:
    return (row["indicator_code"], row["indicator"], row["period"], row["unit"],
            *(row.get(dimension, "") for dimension in GOLD_DIMENSIONS))


def reconcile_candidates(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    """Drop exact cross-resource copies and quarantine semantic-grain conflicts."""
    groups: dict[tuple, list[dict]] = defaultdict(list)
    eligible = []
    for row in rows:
        if row["status"] != "CANDIDATE":
            continue
        if not PERIOD_RE.fullmatch(str(row["period"])) or not row.get("unit"):
            continue
        eligible.append(row)
        groups[_candidate_key(row)].append(row)
    candidates = []
    anomalies = []
    for grain, copies in groups.items():
        value_groups: dict[float, list[dict]] = defaultdict(list)
        for row in copies:
            value_groups[float(row["value"])].append(row)
        if len(value_groups) > 1:
            for row in copies:
                row["status"] = "REVIEW"
                row["source_status"] = "REVIEW"
                row["review_reason"] = "same semantic grain has conflicting source values"
            anomalies.append({"type": "CONFLICTING_GRAIN_VALUES", "grain": grain,
                              "observations": [{"resource_id": row["resource_id"],
                                                "source_cell": row["source_cell"], "value": row["value"]}
                                               for row in copies]})
            continue
        if len(copies) > 1:
            # Prefer a region-specific CKAN resource over the national compilation when
            # the values and complete grain are identical; keep the alternatives in Silver.
            chosen = sorted(copies, key=lambda row: (
                "national" in row["source_title"].casefold(), row["resource_id"], row["source_cell"]
            ))[0]
            candidates.append(chosen)
            anomalies.append({"type": "EXACT_DUPLICATE_GRAIN", "grain": grain,
                              "kept_resource_id": chosen["resource_id"],
                              "excluded_resource_ids": [row["resource_id"] for row in copies if row is not chosen],
                              "value": chosen["value"]})
        else:
            candidates.extend(copies)
    return candidates, anomalies


def _source_coverage(catalog: dict, silver: list[dict], excluded_files: list[dict],
                     material_summaries: list[dict], indicator_summaries: list[dict]) -> list[dict]:
    by_resource = defaultdict(list)
    for row in silver:
        by_resource[row["resource_id"]].append(row)
    summaries = {item["resource_id"]: item for item in material_summaries + indicator_summaries
                 if item.get("resource_id") and item.get("source_file")}
    exclusions_by_resource = defaultdict(list)
    for item in excluded_files:
        exclusions_by_resource[item["resource_id"]].append(item)
    results = []
    for path in sorted(RAW.iterdir()):
        if not path.is_file() or path.name == "download_manifest.csv":
            continue
        source = source_for(path, catalog)
        rows = by_resource.get(source["resource_id"], [])
        status = "PARSED" if rows else "REVIEW_OR_DUPLICATE"
        results.append({**source, "parser_status": status,
                        "silver_rows": len(rows),
                        "gold_candidate_rows": sum(row["status"] == "CANDIDATE" for row in rows),
                        "review_rows": sum(row["status"] != "CANDIDATE" for row in rows),
                        "sheet_count": len([item for item in material_summaries + indicator_summaries
                                             if item.get("resource_id") == source["resource_id"]])
                                       or (1 if path.suffix.lower() == ".csv" else 0),
                        "file_exclusion_count": len(exclusions_by_resource.get(source["resource_id"], []))})
    return results


def build() -> dict:
    catalog = source_catalog()
    cost_index_rows, file_exclusions = parse_cost_index_files(catalog)
    material_rows, material_summaries, material_exclusions = parse_material_workbooks(catalog)
    indicator_rows, indicator_summaries = parse_indicator_files(catalog)
    silver = cost_index_rows + material_rows + indicator_rows
    for row in silver:
        row["domain"] = "Construction"
        row["source_key"] = f"{row['resource_id']}:{row['sha256']}"
        row["source_locator"] = f"{row['source_sheet']}!{row['source_cell']}"
        row["indicator_key"] = f"Construction:{row['indicator_code']}:{row['indicator']}"
        row["geography_scheme"] = "construction-source-location"
        if PERIOD_RE.fullmatch(str(row["period"])):
            row["period_start"] = f"{row['period']}-01-01"
            row["period_end"] = f"{row['period']}-12-31"
        else:
            row["period_start"] = ""
            row["period_end"] = ""
    candidates, duplicate_anomalies = reconcile_candidates(silver)
    for summary in material_summaries + indicator_summaries:
        observations = [row for row in silver if row["resource_id"] == summary.get("resource_id")
                        and row["source_sheet"] == summary.get("sheet")]
        summary["gold_eligible_rows"] = sum(row["status"] == "CANDIDATE" for row in observations)

    # Every source cell may map to at most one Silver observation. Duplicate facts
    # across official resources are handled separately by semantic-grain reconciliation.
    locators = [(row["resource_id"], row["sha256"], row["source_sheet"], row["source_cell"])
                for row in silver]
    if len(locators) != len(set(locators)):
        raise ValueError("Unicité source-celle violée dans Silver Construction")
    if any(not row.get("unit") for row in candidates):
        raise ValueError("Candidat Gold sans unité")
    if any(not PERIOD_RE.fullmatch(str(row["period"])) for row in candidates):
        raise ValueError("Candidat Gold avec période non annuelle")
    if any(row["status"] != "CANDIDATE" for row in candidates):
        raise ValueError("Observation REVIEW proposée à Gold")
    if any(not row["source_url"].startswith("https://data.gov.ma/") for row in silver):
        raise ValueError("Observation provenant d'une source hors data.gov.ma")

    OUT.mkdir(parents=True, exist_ok=True)
    silver_path = OUT / "construction_silver.csv.gz"
    gold_path = OUT / "construction_gold_candidates.csv.gz"
    _rows_to_gzip(silver_path, silver)
    _rows_to_gzip(gold_path, candidates)

    provenance = _source_coverage(catalog, silver, file_exclusions + material_exclusions,
                                  material_summaries, indicator_summaries)
    provenance_path = OUT / "provenance_manifest.jsonl"
    provenance_path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in provenance) + "\n",
                               encoding="utf-8")
    source_value_anomalies = [item for item in file_exclusions
                              if item.get("type") in {"SOURCE_MISSING_VALUE", "VALUE_OUT_OF_DOMAIN"}]
    exact_file_duplicates = [item for item in file_exclusions if item.get("status") == "DUPLICATE_FILE"]
    conflicts = [item for item in duplicate_anomalies if item["type"] == "CONFLICTING_GRAIN_VALUES"]
    exact_duplicate_grains = [item for item in duplicate_anomalies if item["type"] == "EXACT_DUPLICATE_GRAIN"]
    anomalies = {
        "exact_file_duplicates": exact_file_duplicates,
        "source_value_anomaly_count": len(source_value_anomalies),
        "source_value_anomalies": source_value_anomalies,
        "material_sheet_exclusions": material_exclusions,
        "semantic_grain_conflict_count": len(conflicts),
        "semantic_grain_conflict_samples": conflicts[:100],
        "exact_duplicate_grain_count": len(exact_duplicate_grains),
        "exact_duplicate_grain_samples": exact_duplicate_grains[:100],
        "aggregate_rows_excluded": sum(item["overlapping_aggregate_rows_excluded"] for item in material_summaries),
        "review_rows": sum(row["status"] == "REVIEW" for row in silver),
        "notes": [
            "No missing numeric value was coerced to zero.",
            "Only annual observations with an explicit unit and unambiguous grain enter Gold candidates.",
            "Material-workbook T3 overlapping activity/trade rollups are omitted; product-level rows remain.",
            "National source copies remain in Silver but exact duplicate facts are represented once in Gold candidates.",
        ],
    }
    anomaly_path = OUT / "anomalies.json"
    _json(anomaly_path, anomalies)

    try:
        import csv as csv_module
        audit_path = ROOT / "docs/jalon_02_audit_donnees/audit_exhaustif/20261204T171423Z/inventaire_feuilles.csv"
        with audit_path.open(encoding="utf-8-sig", newline="") as stream:
            audited_tables = sum(row["category"] == "Construction" for row in csv_module.DictReader(stream))
    except FileNotFoundError:
        audited_tables = None
    family_counts = Counter(row["indicator_code"] for row in silver)
    status_counts = Counter(row["status"] for row in silver)
    period_spans = defaultdict(list)
    for row in silver:
        period_spans[row["indicator_code"]].append(row["period"])
    coverage = {
        "run_version": VERSION,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "raw_directory": str(RAW), "official_source_constraint": "https://data.gov.ma only",
        "raw_file_count": sum(path.is_file() for path in RAW.iterdir()),
        "official_ok_resource_count": len(catalog), "audited_table_count": audited_tables,
        "silver_observations": len(silver), "gold_candidate_observations": len(candidates),
        "review_observations": status_counts.get("REVIEW", 0),
        "silver_by_indicator_family": dict(family_counts), "silver_by_status": dict(status_counts),
        "files": len(provenance),
        "files_with_observations": sum(item["silver_rows"] > 0 for item in provenance),
        "material_sheets_parsed": len(material_summaries),
        "material_sheets_review": sum(item.get("status") == "REVIEW" for item in material_exclusions),
        "indicator_sheet_count": len(indicator_summaries),
        "candidate_year_ranges": {
            code: [min((p for p in periods if PERIOD_RE.fullmatch(p)), default=""),
                   max((p for p in periods if PERIOD_RE.fullmatch(p)), default="")]
            for code, periods in period_spans.items()
        },
        "unit_inventory": dict(Counter(row["unit"] for row in candidates)),
        "validation": {
            "unique_source_cells": len(locators) == len(set(locators)),
            "gold_only_annual": all(PERIOD_RE.fullmatch(str(row["period"])) for row in candidates),
            "gold_units_present": all(bool(row.get("unit")) for row in candidates),
            "gold_status_candidate_only": all(row["status"] == "CANDIDATE" for row in candidates),
            "official_data_gov_ma_sources_only": all(row["source_url"].startswith("https://data.gov.ma/") for row in silver),
            "duplicate_source_cells": len(locators) - len(set(locators)),
            "semantic_grain_conflicts_quarantined": sum(item["type"] == "CONFLICTING_GRAIN_VALUES" for item in duplicate_anomalies),
            "semantic_exact_duplicates_collapsed": sum(item["type"] == "EXACT_DUPLICATE_GRAIN" for item in duplicate_anomalies),
        },
        "artifacts": {"silver": str(silver_path), "gold_candidates": str(gold_path),
                      "provenance_manifest": str(provenance_path), "anomalies": str(anomaly_path),
                      "coverage": str(OUT / "coverage.json"),
                      "sheet_coverage": str(OUT / "sheet_coverage.csv")},
    }
    audit_tables = []
    audit_inventory = ROOT / "docs/jalon_02_audit_donnees/audit_exhaustif/20261204T171423Z/inventaire_feuilles.csv"
    if audit_inventory.exists():
        with audit_inventory.open(encoding="utf-8-sig", newline="") as stream:
            audit_tables = [row for row in csv.DictReader(stream) if row["category"] == "Construction"]
    material_by_key = {(row["resource_id"], row["sheet"]): row for row in material_summaries}
    material_review = {(row["resource_id"], row.get("sheet", "")): row for row in material_exclusions}
    indicator_by_key = {(row["resource_id"], row["sheet"]): row for row in indicator_summaries}
    duplicate_resource_ids = {row["resource_id"] for row in file_exclusions if row.get("status") == "DUPLICATE_FILE"}
    csv_by_resource = defaultdict(list)
    for row in silver:
        if row["source_sheet"] == "CSV":
            csv_by_resource[row["resource_id"]].append(row)
    sheet_rows = []
    for table in audit_tables:
        identity = (table["resource_id"], table["sheet"])
        parsed = material_by_key.get(identity) or indicator_by_key.get(identity)
        if table["sheet"] == "CSV" and csv_by_resource.get(table["resource_id"]):
            parsed = {"indicator_code": csv_by_resource[table["resource_id"]][0]["indicator_code"],
                      "rows": len(csv_by_resource[table["resource_id"]]),
                      "gold_eligible_rows": sum(row["status"] == "CANDIDATE" for row in
                                                 csv_by_resource[table["resource_id"]])}
        review = material_review.get(identity)
        sheet_rows.append({"table_id": table["table_id"], "resource_id": table["resource_id"],
                           "source_file": table["source_file"], "sheet": table["sheet"],
                           "family": (parsed or {}).get("indicator_code", "cost_index_or_csv"),
                           "audit_status": table["status"],
                           "parse_status": (parsed.get("status") if parsed and parsed.get("status") in {"EMPTY", "REVIEW"}
                                            else "PARSED" if parsed
                                            else "REVIEW" if review
                                            else "DUPLICATE_FILE" if table["resource_id"] in duplicate_resource_ids
                                            else "NO_SPECIALIZED_PARSE"),
                           "silver_rows": (parsed or {}).get("rows", 0),
                           "gold_rows": (parsed or {}).get("gold_eligible_rows", 0),
                           "review_reason": (review or {}).get("reason", "")})
    sheet_path = OUT / "sheet_coverage.csv"
    if sheet_rows:
        columns = list(sheet_rows[0])
        with sheet_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(sheet_rows)
    _json(OUT / "coverage.json", coverage)
    return coverage


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build", action="store_true", help="Create local Silver and Gold-candidate files")
    args = parser.parse_args()
    if not args.build:
        parser.error("Passez --build pour exécuter le parseur local Construction.")
    print(json.dumps(build(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
