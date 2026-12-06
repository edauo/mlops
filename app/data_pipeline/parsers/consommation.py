"""Parser for HCP national consumption tables downloaded from data.gov.ma."""

from __future__ import annotations

import json
import math
import re
import warnings
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from app.data_pipeline.parsers._market_io import (
    base_row, get_source, read_manifest, sha256, workbook_inventory, write_outputs,
)

DOMAIN = "Consommation"


def _key(text: Any) -> str:
    return re.sub(r"\s+", " ", str(text or "").strip().casefold())


def _metadata(path: Path) -> dict[str, str]:
    book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    result: dict[str, str] = {}
    try:
        for sheet in book.worksheets:
            if _key(sheet.title) != "metadata":
                continue
            for left, right in sheet.iter_rows(min_col=1, max_col=2, values_only=True):
                if left is not None and right is not None:
                    result[str(left).strip()] = str(right).strip()
    finally:
        book.close()
    return result


def _unit(metadata: dict[str, str], title: str) -> str | None:
    note = " ".join([metadata.get("Unité", ""), metadata.get("Observation", ""), title]).casefold()
    if not re.search(r"\b(millions?|millions? de|en millions?)\b", note):
        return None
    if "prix constant" in note or "prix de l'année précédente" in note or "prix de l’année précédente" in note or "en volume" in note:
        base = "2014" if "base 2014" in note else "2007" if "base 2007" in note else "unspecified"
        return f"million MAD (chained-volume, base {base})"
    if "dh" in note or "dhs" in note:
        return "million MAD (current prices)"
    return None


def parse() -> dict[str, Any]:
    manifest = read_manifest(DOMAIN)
    inventory: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    data_files: list[tuple[dict[str, str], Path, str]] = []
    metadata_by_title: dict[str, tuple[dict[str, str], Path, dict[str, str]]] = {}
    for record in manifest.values():
        path = get_source(DOMAIN, record)
        sheets = workbook_inventory(path)
        inventory.append({"resource_id": record["ResourceID"], "file": path.relative_to(Path.cwd()).as_posix(),
                          "sha256": sha256(path), "sha256_verified": True, "dataset": record["Dataset"],
                          "source_url": record["SourceURL"], "sheets": sheets})
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        names = list(book.sheetnames)
        book.close()
        title = _key(record["Dataset"])
        if any(_key(name) == "metadata" for name in names):
            metadata_by_title[title] = (record, path, _metadata(path))
        if any(_key(name) == "data" for name in names):
            data_files.append((record, path, next(name for name in names if _key(name) == "data")))

    silver: list[dict[str, Any]] = []
    duplicates: Counter[tuple[str, str, str]] = Counter()
    for record, path, sheet_name in data_files:
        title_key = _key(record["Dataset"])
        meta_pair = metadata_by_title.get(title_key)
        if not meta_pair:
            exclusions.append({"resource_id": record["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                               "source_sheet": sheet_name, "reason": "No companion data.gov.ma Metadata resource with exact dataset title."})
            continue
        metadata_record, metadata_path, metadata = meta_pair
        book = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        sheet = book[sheet_name]
        matrix = list(sheet.iter_rows(values_only=True))
        book.close()
        if len(matrix) < 3:
            exclusions.append({"resource_id": record["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                               "source_sheet": sheet_name, "reason": "Data sheet has fewer than three rows."})
            continue
        unit = _unit(metadata, str(matrix[0][0] or ""))
        if not unit:
            exclusions.append({"resource_id": record["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                               "source_sheet": sheet_name, "reason": "Unit/currency or price basis not explicit in paired metadata and title."})
        first_axis = str(matrix[1][0] or "").strip()
        labels = matrix[0]
        year_cells = matrix[1]
        flat = not first_axis
        for row_no in range(3, len(matrix) + 1):
            row_values = matrix[row_no - 1]
            dimension = {} if flat else {first_axis: str(row_values[0]).strip() if row_values and row_values[0] is not None else ""}
            if dimension and not next(iter(dimension.values())):
                continue
            for column_no in range(2 if flat else 2, len(year_cells) + 1):
                year = year_cells[column_no - 1]
                if year is None or not re.fullmatch(r"\d{4}", str(year).strip()):
                    continue
                value = row_values[column_no - 1] if column_no <= len(row_values) else None
                if value in (None, ""):
                    continue
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                    exclusions.append({"resource_id": record["ResourceID"], "source_file": path.relative_to(Path.cwd()).as_posix(),
                                       "source_sheet": sheet_name, "reason": f"Non-numeric observation at row {row_no}, column {column_no}: {value!r}"})
                    continue
                indicator = str(labels[0] or record["Dataset"]).strip().split(" (En millions", 1)[0].split(" (MILLIONS", 1)[0]
                output = base_row(DOMAIN, record, path, sheet_name, row_no, column_no, indicator,
                                  str(year).strip(), float(value), unit, dimension,
                                  "CANDIDATE" if unit else "REVIEW", "" if unit else "Unit not certified")
                output.update({"metadata_resource_id": metadata_record["ResourceID"],
                               "metadata_file": metadata_path.relative_to(Path.cwd()).as_posix(),
                               "metadata_sha256": sha256(metadata_path), "metadata_source_cell": "Metadata!B4",
                               "base_year": "2014" if "base 2014" in _key(record["Dataset"]) else "2007" if "base 2007" in _key(record["Dataset"]) else "",
                               "source_row": row_no, "source_column": column_no,
                               "source_cell": f"{sheet_name}!{chr(64+column_no)}{row_no}"})
                key = (indicator, str(year).strip(), json.dumps(dimension, sort_keys=True, ensure_ascii=False))
                duplicates[key] += 1
                silver.append(output)
    duplicate_keys = [key for key, count in duplicates.items() if count > 1]
    report = write_outputs(DOMAIN, silver, exclusions, inventory, {
        "dataset_resource_count": len(manifest), "data_workbooks": len(data_files),
        "metadata_workbooks": len(metadata_by_title), "logical_duplicate_observation_keys": len(duplicate_keys),
        "duplicate_note": "Repeated values across identical title/basis resources remain separate provenance records; no source was silently dropped.",
    })
    report["duplicate_observation_keys"] = [list(key) for key in duplicate_keys]
    report["price_basis_rule"] = "Current prices and chained-volume series remain distinct; no rebasing or deflation performed."
    (Path.cwd() / report["outputs"]["silver"]).parent.joinpath("quality_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")
        print(json.dumps(parse(), ensure_ascii=False, indent=2))
