"""Parser for investment, enterprise finance and project activity resources."""

from __future__ import annotations

import json
import math
import warnings
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.data_pipeline.parsers._market_io import (
    base_row,
    get_source,
    read_manifest,
    sha256,
    workbook_inventory,
    write_outputs,
)

DOMAIN = "Entrepreneuriat"
# data.gov.ma files the insurers' balance sheets and investments under the
# enterprise theme, but they describe the insurance sector: publish them in the
# Assurances Gold domain (no other resource of that domain carries these series).
INSURANCE_DOMAIN = "Assurances"
INSURANCE_DATASET_MARKERS = (
    "compte de patrimoine des entreprises d'assurances",
    "évolution des placements des entreprises d'assurance",
)


def target_domain(dataset_title: str) -> str:
    """Gold domain of a resource listed under the Entrepreneuriat theme."""
    title = dataset_title.casefold().replace("’", "'")
    return INSURANCE_DOMAIN if any(marker in title for marker in INSURANCE_DATASET_MARKERS) else DOMAIN


def _exclude(exclusions: list[dict[str, str]], record: dict[str, str], path: Path,
             reason: str, sheet: str = "") -> None:
    exclusions.append({"resource_id": record["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                       "source_sheet": sheet, "reason": reason})


def _row(silver: list[dict[str, Any]], record: dict[str, str], path: Path, sheet: str,
         row_no: int, col_no: int, label: str, period: str, value: Any, unit: str,
         dimensions: dict[str, str], measure: str = "flow", aggregation: str = "non_additive",
         status: str = "CANDIDATE", reason: str = "") -> None:
    if value is None or value == "":
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        raise ValueError(f"Non-numeric value {record['ResourceID']} {sheet}!R{row_no}C{col_no}: {value!r}")
    out = base_row(target_domain(record["Dataset"]), record, path, sheet, row_no, col_no, label, period, float(value), unit,
                   dimensions, status, reason, measure_type=measure)
    out["source_cell"] = f"{sheet}!R{row_no}C{col_no}"
    silver.append(out)


def _workbook(path: Path):
    return load_workbook(path, read_only=True, data_only=True, keep_links=False)


def parse() -> dict[str, Any]:
    manifest = read_manifest(DOMAIN)
    inventory, silver, exclusions = [], [], []
    exact_hashes: dict[str, list[dict[str, str]]] = defaultdict(list)
    for meta in manifest.values():
        path = get_source(DOMAIN, meta)
        exact_hashes[sha256(path)].append(meta)
        inventory.append({"resource_id": meta["ResourceID"], "file": path.relative_to(Path.cwd()).as_posix(),
                          "sha256": sha256(path), "sha256_verified": True, "dataset": meta["Dataset"],
                          "source_url": meta["SourceURL"], "sheets": workbook_inventory(path)})

    insurance = [m for m in manifest.values() if "compte de patrimoine des entreprises d'assurances" in m["Dataset"].casefold()]
    def insurance_period_count(meta: dict[str, str]) -> int:
        path = get_source(DOMAIN, meta)
        book = _workbook(path)
        sheet = book[book.sheetnames[0]]
        count = sum(isinstance(value, (date, datetime)) for value in next(sheet.iter_rows(min_row=3, max_row=3, values_only=True)))
        book.close()
        return count

    # The file covering the longest observed range is the canonical candidate only after
    # verifying exact equality across all common source labels and dates below.
    insurance_sorted = sorted(insurance, key=insurance_period_count, reverse=True)
    insurance_equivalent = len(insurance_sorted) < 2
    if len(insurance_sorted) > 1:
        snapshots = []
        for meta in insurance_sorted:
            path = get_source(DOMAIN, meta)
            book = _workbook(path)
            sheet = book[book.sheetnames[0]]
            matrix = list(sheet.iter_rows(values_only=True))
            book.close()
            dates = {value.date().isoformat() if isinstance(value, datetime) else value.isoformat(): i
                     for i, value in enumerate(matrix[2]) if isinstance(value, (date, datetime))}
            lines = {str(row[0]).strip(): row for row in matrix[3:] if row and row[0] is not None}
            snapshots.append((dates, lines))
        common_dates = set(snapshots[0][0]) & set(snapshots[1][0])
        common_lines = set(snapshots[0][1]) & set(snapshots[1][1])
        insurance_equivalent = bool(common_dates and common_lines) and all(
            snapshots[0][1][label][snapshots[0][0][day]] == snapshots[1][1][label][snapshots[1][0][day]]
            for day in common_dates for label in common_lines
        )
    for index, meta in enumerate(insurance_sorted):
        path = get_source(DOMAIN, meta)
        book = _workbook(path)
        sheet = book[book.sheetnames[0]]
        matrix = list(sheet.iter_rows(values_only=True))
        book.close()
        status = "CANDIDATE" if index == 0 and insurance_equivalent else "REVIEW"
        review_reason = ("Exact overlapping values match the longer source version; retained as review-only duplicate lineage." if index else
                         "Different source version overlaps another resource; values were not proven identical.") if status == "REVIEW" else ""
        unit_note = str(matrix[1][0] or "") if len(matrix) > 1 else ""
        if "encours en mdh" not in unit_note.casefold():
            _exclude(exclusions, meta, path, "Balance-sheet unit is not explicitly MDH.", sheet.title)
            continue
        date_cols: dict[int, str] = {}
        for col, value in enumerate(matrix[2], 1):
            if isinstance(value, datetime):
                date_cols[col] = value.date().isoformat()
            elif isinstance(value, date):
                date_cols[col] = value.isoformat()
        if not date_cols:
            _exclude(exclusions, meta, path, "No date cells in the period header row.", sheet.title)
            continue
        for row_no, values in enumerate(matrix[3:], 4):
            label = str(values[0]).strip() if values and values[0] is not None else ""
            if not label:
                continue
            if label.casefold() in {"total", "actif", "passif"} or label.casefold().startswith("total "):
                _exclude(exclusions, meta, path,
                         f"Non-additive subtotal/header row omitted from observation facts: {label!r}; source row {row_no}.", sheet.title)
                continue
            for col, period in date_cols.items():
                value = values[col - 1] if col - 1 < len(values) else None
                if value is None:
                    continue
                _row(silver, meta, path, sheet.title, row_no, col, "insurance_balance_sheet:" + label,
                     period, value, "MDH", {"balance_sheet_line": label, "sector": "insurance and reinsurance"},
                     measure="stock", status=status, reason=review_reason)
                silver[-1]["frequency"] = "quarterly"

    placements = next((m for m in manifest.values() if "évolution des placements des entreprises d'assurance" in m["Dataset"].casefold()), None)
    if placements:
        path = get_source(DOMAIN, placements)
        book = _workbook(path)
        sheet = book[book.sheetnames[0]]
        for row_no, values in enumerate(sheet.iter_rows(values_only=True), 1):
            label = str(values[0]).strip() if values and values[0] is not None else ""
            if not label:
                continue
            for col, year in enumerate(values[1:4], 2):
                if isinstance(year, (int, float)) and int(year) == year:
                    value = values[col - 1]
                    _row(silver, placements, path, sheet.title, row_no, col, "insurance_investments:" + label,
                         str(int(year)), value, "million MAD", {"investment_type": label, "sector": "insurance"},
                         measure="stock")
        book.close()

    # The 2021 source explicitly states MAD and separates province, investment, and jobs columns.
    province21 = next((m for m in manifest.values() if "répartition de l'investissement et des emplois directs provisoires au titre de l'année 2021" in m["Dataset"].casefold()), None)
    if province21:
        path = get_source(DOMAIN, province21)
        book = _workbook(path)
        sheet = book[book.sheetnames[0]]
        matrix = list(sheet.iter_rows(values_only=True))
        book.close()
        header = next((i for i, row in enumerate(matrix) if len(row) >= 3 and "provinces" in str(row[0] or "").casefold()), None)
        if header is None:
            _exclude(exclusions, province21, path, "Could not identify the explicit province/investment/jobs header.", sheet.title)
        else:
            for row_no in range(header + 2, len(matrix) + 1):
                row = matrix[row_no - 1]
                province = str(row[0]).strip() if row and row[0] is not None else ""
                if not province:
                    continue
                if "total" in province.casefold() or "répartition" in province.casefold():
                    continue
                if len(row) < 3 or not all(isinstance(row[i], (int, float)) and not isinstance(row[i], bool) for i in (1, 2)):
                    if row_no > header + 2:
                        break
                    _exclude(exclusions, province21, path, "Unexpected row before province values.", sheet.title)
                    continue
                _row(silver, province21, path, sheet.title, row_no, 2, "projected_investment", "2021", row[1],
                     "", {"province": province, "project_status": "approved CRUI"}, measure="flow",
                     status="REVIEW", reason="Investment unit is not stated in the source workbook.")
                _row(silver, province21, path, sheet.title, row_no, 3, "projected_direct_jobs", "2021", row[2],
                     "jobs", {"province": province, "project_status": "approved CRUI"}, measure="count")

    # The 2020 table is a pivot with nested province and sector totals; preserve audit and quarantine it.
    province20 = next((m for m in manifest.values() if "répartition de l'investissement et des emplois directs provisoires au titre de l'année 2020" in m["Dataset"].casefold()), None)
    if province20:
        path = get_source(DOMAIN, province20)
        _exclude(exclusions, province20, path,
                 "Pivot mixes province subtotal and activity-component rows, uses blank grouping labels, and records NC cells; no safe non-overlapping grain was established.", "Feuil1")

    for meta in manifest.values():
        if meta in insurance or meta is placements or meta is province21 or meta is province20:
            continue
        path = get_source(DOMAIN, meta)
        if "liaisons data entreprises" in meta["Dataset"].casefold():
            reason = "Broadband-link counts have no stated unit, reference population, or clearly defined period semantics in the source workbook."
        elif "chiffres relatifs à l'investissement" in meta["Dataset"].casefold():
            reason = "Multi-panel dashboard mixes investment and employment dimensions across unrelated row/column blocks; no complete cell-to-dimension mapping was certified."
        else:
            reason = "No specialist semantic rule for this resource; excluded pending explicit indicator, unit, period, and grain mapping."
        _exclude(exclusions, meta, path, reason)

    report = write_outputs(DOMAIN, silver, exclusions, inventory, {
        "dataset_resource_count": len(manifest), "duplicate_raw_hash_groups": [ids for ids in exact_hashes.values() if len(ids) > 1],
        "duplicate_source_versions": len(insurance),
        "notes": "The 2020 pivot and dashboard resources are intentionally quarantined. No inferred categories or units were used.",
    })
    return report


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
        print(json.dumps(parse(), ensure_ascii=False, indent=2))
