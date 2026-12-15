"""Parser for annual physical transport and logistics indicators."""

import re
from pathlib import Path

from app.data_pipeline.parsers._common import observation, run, text, year


def parse(path: Path, meta: dict, sheets_found):
    records = []
    for sheet, matrix in sheets_found:
        if not matrix:
            continue
        # The 2011 workbook has a single row of calendar years and labels with explicit units.
        header_at = next((idx for idx, row in enumerate(matrix[:8])
                          if sum(year(value) is not None for value in row) >= 3), None)
        if header_at is None:
            continue
        headers = [(col + 1, year(value)) for col, value in enumerate(matrix[header_at]) if year(value)]
        if len(headers) < 3:
            continue
        for row_no, row in enumerate(matrix[header_at + 1:], header_at + 2):
            label = text(row[0]) if row else ""
            if not label:
                continue
            unit_match = re.search(r"\(([^()]*(?:en|%|km|jour)[^()]*)\)", label, re.I)
            if not unit_match:
                continue
            unit = unit_match.group(1).strip()
            clean_label = re.sub(r"\s*\([^()]*\)\s*", " ", label).strip()
            for col, period in headers:
                if col <= len(row) and isinstance(row[col - 1], (int, float)):
                    value = float(row[col - 1])
                    issue = "Valeur nulle à vérifier dans source historique" if value == 0 else ""
                    records.append(observation("Transport_Logistique", meta, sheet, row_no, col,
                        clean_label, value, unit, "annual", period,
                        {"geography": "Maroc"}, "rate" if "%" in unit else "flow_or_stock", issue=issue))
    if not records:
        return [], "Aucun tableau transport de séries annuelles civiles et unités explicites; les données télécoms logées dans ce dossier sont hors domaine."
    return records, ""


def build(root: Path | None = None):
    return run(root or Path(__file__).resolve().parents[3], "Transport_Logistique", parse)
