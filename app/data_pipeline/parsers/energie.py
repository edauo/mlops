"""Parser for explicitly annual energy production and infrastructure indicators."""

import re
from pathlib import Path

from app.data_pipeline.parsers._common import observation, run, text, year


def parse(path: Path, meta: dict, sheets_found):
    records = []
    for sheet, matrix in sheets_found:
        headers = []
        for row_no, row in enumerate(matrix[:8], 1):
            found = [(idx + 1, year(value)) for idx, value in enumerate(row) if year(value)]
            if len(found) >= 3:
                headers = [(row_no, found)]
                break
        if not headers:
            continue
        header_row, years = headers[0]
        current_unit = ""
        current_section = ""
        for row_no in range(header_row + 1, len(matrix) + 1):
            row = matrix[row_no - 1]
            label = text(row[0]) if row else ""
            if not label:
                continue
            indented = isinstance(row[0], str) and row[0][:1].isspace()
            has_values = any(isinstance(row[col - 1], (int, float)) for col, _ in years if col <= len(row))
            if not has_values:
                current_section = f"{label} (section ligne {row_no})" if label.casefold().startswith("structure") else label
            unit_match = re.search(r"\(([^()]*(?:en|%|dh)[^()]*)\)", label, re.I)
            if unit_match and not has_values:
                current_unit = unit_match.group(1).strip()
                continue
            if not has_values:
                continue
            unit_match = re.search(r"\(([^()]*(?:en|%|dh)[^()]*)\)", label, re.I)
            unit = unit_match.group(1).strip() if unit_match else current_unit
            if not unit:
                continue
            clean_label = re.sub(r"\s*\([^()]*\)\s*", " ", label).strip()
            # Numeric year columns only; averages and academic-year spans are not annual facts.
            for col, period in years:
                if col > len(row) or not isinstance(row[col - 1], (int, float)):
                    continue
                indicator = f"{current_section}: {clean_label}" if indented and current_section else clean_label
                records.append(observation("Energie", meta, sheet, row_no, col,
                    indicator, float(row[col - 1]), unit, "annual", period,
                    {"series_group": current_section or path.stem.split("_")[0]},
                    "rate" if "%" in unit else "flow_or_stock"))
            if not indented:
                current_section = clean_label
    if not records:
        return [], "Aucun tableau avec au moins trois colonnes année civiles et une unité explicite; périodes moyennes et académiques exclues."
    return records, ""


def build(root: Path | None = None):
    return run(root or Path(__file__).resolve().parents[3], "Energie", parse)
