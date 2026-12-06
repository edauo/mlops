"""Parse legacy BTP indicator sheets and preserve ambiguous time grains for review."""

from __future__ import annotations

import re
from pathlib import Path

import xlrd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from app.data_pipeline.parsers.construction_common import RAW, key, number, source_for, text

YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")


def _unit(label: str, inherited: str = "") -> tuple[str, str]:
    match = re.search(r"\(([^()]*)\)", label)
    note = text(match.group(1)) if match else inherited
    normalized = key(note)
    if "milliers de tonnes" in normalized:
        return "thousand_tonnes", note
    if "milliers" in normalized and "dh" in normalized:
        return "thousand_MAD", note
    if "milliards" in normalized and ("dh" in normalized or "mad" in normalized):
        return "billion_MAD", note
    if "millions" in normalized and ("dh" in normalized or "mad" in normalized):
        return "million_MAD", note
    if "nombre" in normalized or "effectif" in normalized:
        return "count", note
    if "%" in note or "pour cent" in normalized:
        return "percent", note
    return "", note


def parse_legacy_btp_xls(path: Path, catalog: dict[str, dict[str, str]]) -> tuple[list[dict], list[dict]]:
    source = source_for(path, catalog)
    book = xlrd.open_workbook(path, on_demand=True)
    outputs: list[dict] = []
    sheets: list[dict] = []
    try:
        for sheet in book.sheets():
            if sheet.nrows == 0 or sheet.ncols == 0:
                sheets.append({"resource_id": source["resource_id"], "sheet": sheet.name,
                               "status": "EMPTY", "rows": 0, "reason": "Feuille vide à la source"})
                continue
            year_row = next((r for r in range(min(sheet.nrows, 8))
                             if sum(isinstance(v, (int, float)) and float(v).is_integer()
                                    and 1900 <= v <= 2100 for v in sheet.row_values(r)) >= 3), None)
            if year_row is None:
                sheets.append({"resource_id": source["resource_id"], "sheet": sheet.name,
                               "status": "REVIEW", "rows": 0, "reason": "En-tête annuel absent"})
                continue
            years = {col: str(int(value)) for col, value in enumerate(sheet.row_values(year_row))
                     if isinstance(value, (int, float)) and float(value).is_integer() and 1900 <= value <= 2100}
            section = ""
            inherited_unit = ""
            count = 0
            for row_idx in range(year_row + 1, sheet.nrows):
                label = text(sheet.cell_value(row_idx, 0))
                if not label:
                    continue
                values = [(col, number(sheet.cell_value(row_idx, col))) for col in years]
                if not any(value is not None for _, value in values):
                    section = label
                    inherited_unit, _ = _unit(label)
                    continue
                unit, unit_note = _unit(label, inherited_unit)
                indicator_label = f"{section} — {label}" if section and key(section) != "batiment et travaux publics" else label
                row_status = "CANDIDATE" if unit else "REVIEW"
                for col, value in values:
                    if value is None:
                        continue
                    if value < 0:
                        row_status = "REVIEW"
                    cell = f"{get_column_letter(col + 1)}{row_idx + 1}"
                    outputs.append({
                        **source, "source_sheet": sheet.name, "source_row": row_idx + 1,
                        "source_column": get_column_letter(col + 1), "source_cell": cell,
                        "period": years[col], "frequency": "annual", "base_year": "",
                        "indicator_code": "construction_sector_indicator", "indicator": indicator_label,
                        "indicator_label": indicator_label, "measure_type": "source_measure",
                        "aggregation": "non_additive", "unit": unit or "unspecified",
                        "unit_note": unit_note, "value": value,
                        "value_raw": str(sheet.cell_value(row_idx, col)),
                        "geography_level": "national", "region": "National", "locality": "", "agglomeration": "",
                        "building_type": "", "standing": "", "trade": "", "activity": "",
                        "product": "", "variety": "", "weighting_scheme": "",
                        "status": row_status, "source_status": row_status,
                    })
                    count += 1
            sheets.append({"resource_id": source["resource_id"], "source_file": source["source_file"],
                           "sheet": sheet.name, "status": "CANDIDATE" if count else "REVIEW",
                           "rows": count, "periods": list(years.values()), "time_grain": "annual"})
    finally:
        book.release_resources()
    return outputs, sheets


def parse_sector_indicator_xlsx(path: Path, catalog: dict[str, dict[str, str]]) -> tuple[list[dict], list[dict]]:
    source = source_for(path, catalog)
    workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    outputs: list[dict] = []
    summaries: list[dict] = []
    try:
        for sheet in workbook.worksheets:
            matrix = list(sheet.iter_rows(values_only=True))
            period_header = next((row_no for row_no in range(1, min(len(matrix), 10) + 1)
                                  if sum(bool(text(value)) and bool(re.match(r"^\d{4}(?:[-/]\d{2,4})?$", text(value)))
                                         for value in matrix[row_no - 1]) >= 3), None)
            if not period_header:
                summaries.append({"resource_id": source["resource_id"], "sheet": sheet.title,
                                  "status": "REVIEW", "rows": 0, "reason": "En-tête de période absent"})
                continue
            period_cols = {}
            for col, raw_period in enumerate(matrix[period_header - 1], start=1):
                period_text = text(raw_period)
                if re.match(r"^\d{4}(?:[-/]\d{2,4})?$", period_text):
                    period_cols[col] = period_text
            section = ""
            inherited_unit = ""
            count = 0
            for row_no, row in enumerate(matrix[period_header:], start=period_header + 1):
                label = text(row[0] if row else "")
                if not label:
                    continue
                unit, unit_note = _unit(label, inherited_unit)
                values = [(col, number(row[col - 1] if col - 1 < len(row) else None))
                          for col in period_cols]
                if not any(value is not None for _, value in values):
                    section = label
                    inherited_unit, _ = _unit(label)
                    continue
                indicator_label = f"{section} — {label}" if section and key(section) not in {
                    "indicateurs sectoriels", "5 batiment et travaux publics"} else label
                # Periods like 2015/16 and 2010-15 are source-reported spans/averages.
                # Gold accepts annual, quarterly, monthly or exact-date periods only.
                exact_years = all(YEAR_RE.fullmatch(period) for period in period_cols.values())
                status = "CANDIDATE" if unit and exact_years else "REVIEW"
                for col, value in values:
                    if value is None:
                        continue
                    cell = f"{get_column_letter(col)}{row_no}"
                    outputs.append({
                        **source, "source_sheet": sheet.title, "source_row": row_no,
                        "source_column": get_column_letter(col), "source_cell": cell,
                        "period": period_cols[col], "frequency": "annual" if YEAR_RE.fullmatch(period_cols[col]) else "multi_year_or_fiscal",
                        "base_year": "", "indicator_code": "construction_sector_indicator",
                        "indicator": indicator_label, "indicator_label": indicator_label,
                        "measure_type": "source_measure", "aggregation": "non_additive",
                        "unit": unit or "unspecified", "unit_note": unit_note, "value": value,
                        "value_raw": str(row[col - 1]), "geography_level": "national",
                        "region": "National", "locality": "", "agglomeration": "", "building_type": "",
                        "standing": "", "trade": "", "activity": "", "product": "",
                        "variety": "", "weighting_scheme": "", "status": status,
                        "source_status": status,
                    })
                    count += 1
            summaries.append({"resource_id": source["resource_id"], "source_file": source["source_file"],
                              "sheet": sheet.title, "status": "REVIEW", "rows": count,
                              "periods": list(period_cols.values()), "time_grain": "mixed_span_or_fiscal",
                              "reason": "Périodes 2010-15 et 2015/16 à 2019/20 non compatibles avec une année civile.",
                              "gold_eligible_rows": sum(row["status"] == "CANDIDATE" for row in outputs
                                                         if row["source_sheet"] == sheet.title and row["resource_id"] == source["resource_id"])})
    finally:
        workbook.close()
    return outputs, summaries


def parse_indicator_files(catalog: dict[str, dict[str, str]]) -> tuple[list[dict], list[dict]]:
    outputs: list[dict] = []
    summaries: list[dict] = []
    for path in sorted(RAW.iterdir()):
        if path.suffix.lower() == ".xls":
            records, report = parse_legacy_btp_xls(path, catalog)
            outputs.extend(records)
            summaries.extend(report)
        elif path.suffix.lower() == ".xlsx" and "indicateurs sectoriels" in key(path.name):
            records, report = parse_sector_indicator_xlsx(path, catalog)
            outputs.extend(records)
            summaries.extend(report)
    return outputs, summaries
