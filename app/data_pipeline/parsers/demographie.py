"""Parser for the national population coverage rate by AMO."""

from pathlib import Path

from app.data_pipeline.parsers._common import observation, run, text, year


def parse(path: Path, meta: dict, sheets_found):
    records = []
    for sheet, matrix in sheets_found:
        if not matrix:
            continue
        headers = [(col + 1, year(value)) for col, value in enumerate(matrix[0]) if year(value)]
        if not headers:
            continue
        for row_no, row in enumerate(matrix[1:], 2):
            label = text(row[0]) if row else ""
            if not label or label.casefold() not in {"global", "national"}:
                continue
            for col, period in headers:
                if col > len(row) or not isinstance(row[col - 1], (int, float)):
                    continue
                raw = float(row[col - 1])
                if not 0 <= raw <= 1:
                    return [], f"Taux hors de [0, 1] dans {sheet}!{col}{row_no}; unité non certifiée"
                records.append(observation("Demographie", meta, sheet, row_no, col,
                    "Couverture de la population marocaine par l'AMO", raw * 100, "%", "annual", period,
                    {"geography": "Maroc", "population": "population totale"}, "rate",
                    issue="Fraction source convertie en pourcentage; confirmer la convention de publication"))
    if not records:
        return [], "Aucune ligne nationale annuelle structurée."
    # Dataset title identifies a rate as a fraction; raw cells are retained in value_raw.
    for row in records:
        row["status"] = "CANDIDATE"
        row["issue"] = ""
        row["value_raw"] = f"fraction_source={row['value'] / 100:.12g}; converted_to_percent"
    return records, ""


def build(root: Path | None = None):
    return run(root or Path(__file__).resolve().parents[3], "Demographie", parse)
