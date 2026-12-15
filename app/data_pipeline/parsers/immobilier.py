"""Parser for OPCI assets and real-estate-agent fee tables."""

from __future__ import annotations

import json
import math
import re
import warnings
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

DOMAIN = "Immobilier"


def _put(silver: list[dict[str, Any]], meta: dict[str, str], path: Path, sheet: str,
         r: int, c: int, label: str, period: str, value: Any, unit: str | None,
         dimensions: dict[str, str], status: str, reason: str, frequency: str,
         exclusions: list[dict[str, str]]) -> None:
    if value is None or value == "":
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
        exclusions.append({"resource_id": meta["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                           "source_sheet": sheet, "source_cell": f"{sheet}!R{r}C{c}",
                           "reason": f"Non-numeric/missing marker {value!r}; no numeric observation emitted."})
        return
    out = base_row(DOMAIN, meta, path, sheet, r, c, label, period, float(value), unit,
                   dimensions, status, reason, measure_type="stock")
    out["frequency"] = frequency
    out["source_cell"] = f"{sheet}!R{r}C{c}"
    silver.append(out)


def _region(title: str) -> str:
    match = re.search(r"région\s+(?:de\s+)?(.+?)(?:\s+20\d{2}|$)", title, re.I)
    return match.group(1).strip(" .-") if match else ""


def _semester(text: str) -> tuple[str, str] | None:
    match = re.search(r"(1|2)(?:er|e|ème|eme)?\s+semestre\s+(20\d{2})", str(text), re.I)
    if not match:
        return None
    half, year = int(match.group(1)), int(match.group(2))
    return f"{year}-H{half}", f"{year}-{6 if half == 1 else 12}-30" if half == 1 else f"{year}-12-31"


def parse() -> dict[str, Any]:
    manifest = read_manifest(DOMAIN)
    inventory: list[dict[str, Any]] = []
    silver: list[dict[str, Any]] = []
    exclusions: list[dict[str, str]] = []
    for meta in manifest.values():
        path = get_source(DOMAIN, meta)
        inventory.append({"resource_id": meta["ResourceID"], "file": path.relative_to(Path.cwd()).as_posix(),
                          "sha256": sha256(path), "sha256_verified": True, "dataset": meta["Dataset"],
                          "source_url": meta["SourceURL"], "sheets": workbook_inventory(path)})
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        if "Organismes de Placement Collectif Immobilier" in meta["Dataset"]:
            sheet = book[book.sheetnames[0]]
            matrix = list(sheet.iter_rows(values_only=True))
            unit_note = str(matrix[1][0] or "") if len(matrix) > 1 else ""
            unit = "MDH" if "encours en mdh" in unit_note.casefold() else None
            periods = {}
            for col, header in enumerate(matrix[2], 1):
                parsed = _semester(str(header))
                if parsed:
                    periods[col] = parsed
            if not unit:
                exclusions.append({"resource_id": meta["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                                   "source_sheet": sheet.title, "reason": "OPCI balance sheet has no explicit unit."})
            if not periods:
                exclusions.append({"resource_id": meta["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                                   "source_sheet": sheet.title, "reason": "Could not parse semester periods."})
            for row_no, row in enumerate(matrix[3:], 4):
                label = str(row[0]).strip() if row and row[0] is not None else ""
                if not label:
                    continue
                for col, (period, _end) in periods.items():
                    value = row[col - 1] if col - 1 < len(row) else None
                    _put(silver, meta, path, sheet.title, row_no, col, "opci_balance_sheet:" + label,
                         period, value, unit, {"balance_sheet_line": label}, "REVIEW",
                         "Explicit MDH stock, but existing Gold period parser cannot represent semiannual intervals without loss.", "semiannual", exclusions)
            book.close()
            continue

        if "montants moyens honoraires des agents immobiliers" in meta["Dataset"].casefold():
            sheet = book[book.sheetnames[0]]
            matrix = list(sheet.iter_rows(values_only=True))
            region = _region(meta["Dataset"])
            current_city = ""
            current_habitat = ""
            current_group = ""
            for col, year in enumerate(matrix[2], 1):
                if col >= 4 and "montants" in str(matrix[1][col - 1] or "").casefold():
                    current_group = "amount"
                elif col >= 4 and "indice" in str(matrix[1][col - 1] or "").casefold():
                    current_group = "index"
                elif col >= 4 and isinstance(year, (int, float)) and int(year) == year:
                    # Merged group heading cells are blank after the first year; continue its group.
                    pass
                if col >= 4 and isinstance(year, (int, float)) and int(year) == year:
                    if col > 4 and matrix[1][col - 1] is None and not current_group:
                        raise ValueError(f"Missing amount/index block header in {path} column {col}")
            active_group = "amount"
            for col in range(4, len(matrix[2]) + 1):
                top_group = str(matrix[1][col - 1] or "").casefold()
                if "montants" in top_group:
                    active_group = "amount"
                elif "indice" in top_group:
                    active_group = "index"
                if isinstance(matrix[2][col - 1], (int, float)) and int(matrix[2][col - 1]) == matrix[2][col - 1]:
                    year = str(int(matrix[2][col - 1]))
                    # These tables omit a printed unit for amount and the index reference/base.
                    label_group = "average_agent_fee" if active_group == "amount" else "agent_fee_index"
                    for row_no in range(4, len(matrix) + 1):
                        row = matrix[row_no - 1]
                        city_cell = str(row[0]).strip() if row and row[0] is not None else ""
                        habitat_cell = str(row[1]).strip() if len(row) > 1 and row[1] is not None else ""
                        size_cell = str(row[2]).strip() if len(row) > 2 and row[2] is not None else ""
                        value = row[col - 1] if col - 1 < len(row) else None
                        if city_cell and not re.search(r"^(tableau|total|source|région\s*$)", city_cell, re.I):
                            current_city = city_cell
                        if habitat_cell:
                            current_habitat = habitat_cell
                        if value is None:
                            continue
                        is_index = active_group == "index"
                        _put(silver, meta, path, sheet.title, row_no, col, label_group, year, value,
                             None, {"region": region, "agglomeration": current_city,
                                    "habitat_type": current_habitat, "envergure_raw": size_cell,
                                    "row_aggregate_label": city_cell if "total" in city_cell.casefold() else "",
                                    "source_measure_block": active_group},
                             "REVIEW", "Amount unit is absent in workbook; index base/definition is absent." if is_index else
                             "Average-fee unit is absent in workbook; retain only within-series exploration pending certification.", "annual", exclusions)
            book.close()
            continue

        # Contact lists are valid reference documents, but do not contain economic observations.
        sheet = book[book.sheetnames[0]]
        exclusions.append({"resource_id": meta["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                           "source_sheet": sheet.title,
                           "reason": "Directory of fixed telephone lines and addresses; not a market indicator or time series."})
        book.close()

    report = write_outputs(DOMAIN, silver, exclusions, inventory, {
        "dataset_resource_count": len(manifest),
        "honoraria_resource_count": sum("montants moyens honoraires des agents immobiliers" in m["Dataset"].casefold() for m in manifest.values()),
        "opci_resource_count": sum("Organismes de Placement Collectif Immobilier" in m["Dataset"] for m in manifest.values()),
        "notes": "Fees and indices are preserved in Silver, but withheld from Gold until unit/base are documented; OPCI is withheld pending semiannual Gold periods.",
    })
    return report


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
        print(json.dumps(parse(), ensure_ascii=False, indent=2))
