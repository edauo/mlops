"""Narrow parser for annual insurance-market series and AMO coverage by sex."""

from pathlib import Path
import re

from app.data_pipeline.parsers._common import observation, run, text, year


def parse(path: Path, meta: dict, sheets_found):
    records = []
    for sheet, matrix in sheets_found:
        if not matrix:
            continue
        # Life-account matrix: repeated 2022-2024 columns under explicit business lines.
        if "compte-technique-vie" in sheet.casefold() and len(matrix) >= 3:
            years = [(col + 1, year(value)) for col, value in enumerate(matrix[1]) if year(value)]
            category = ""
            categories = {}
            year_columns = {col for col, _ in years}
            for col, value in enumerate(matrix[0], 1):
                if text(value):
                    category = text(value)
                if col in year_columns:
                    categories[col] = category
            unit_text = " ".join(text(v) for row in matrix for v in row if v)
            if "million" in unit_text.casefold():
                for row_no, row in enumerate(matrix[2:], 3):
                    label = text(row[0]) if row else ""
                    if not label:
                        continue
                    for col, period in years:
                        if col <= len(row) and isinstance(row[col - 1], (int, float)):
                            records.append(observation("Assurances", meta, sheet, row_no, col,
                                label, float(row[col - 1]), "million MAD", "annual", period,
                                {"insurance_line": categories.get(col, "unknown")}, "flow"))
            continue
        # Historical simple annual indicators (2005-2009), units embedded in labels.
        if path.suffix.casefold() == ".xls" and "indicateurs_assurances" in path.stem.casefold() and len(matrix) > 1:
            years = [(col, year(value)) for col, value in enumerate(matrix[0][1:], 2) if year(value)]
            if len(years) >= 3:
                current_unit = ""
                for row_no, row in enumerate(matrix[1:], 2):
                    label = text(row[0]) if row else ""
                    if not label:
                        continue
                    match = re.search(r"\(([^()]*)\)", label)
                    if match:
                        current_unit = match.group(1).strip()
                    if not current_unit:
                        continue
                    for col, period in years:
                        if col <= len(row) and isinstance(row[col - 1], (int, float)):
                            records.append(observation("Assurances", meta, sheet, row_no, col,
                                label, float(row[col - 1]), current_unit, "annual", period,
                                {"insurance_line": label}, "rate" if "%" in current_unit else "flow"))
                continue
        # The sector workbook labels academic/fiscal spans. Keep the values for review only.
        if "indicateurs sectoriels" in " ".join(text(v) for row in matrix[:4] for v in row).casefold() and len(matrix) > 5:
            header = next((row for row in matrix[:8] if any("/" in text(v) for v in row)), None)
            if header:
                spans = [(col + 1, text(value)) for col, value in enumerate(header)
                         if re.fullmatch(r"20\d{2}/\d{2}", text(value))]
                if spans:
                    unit = ""
                    for row_no, row in enumerate(matrix, 1):
                        label = text(row[0]) if row else ""
                        match = re.search(r"\(([^()]*)\)", label)
                        if match:
                            unit = match.group(1).strip()
                        if not label or not unit:
                            continue
                        for col, period in spans:
                            if col <= len(row) and isinstance(row[col - 1], (int, float)):
                                records.append(observation("Assurances", meta, sheet, row_no, col,
                                    label, float(row[col - 1]), unit, "financial_year", period,
                                    {"insurance_line": label}, "rate" if "%" in unit else "measure",
                                    issue="Période source 2015/16 etc. à valider avant projection Gold"))
                    continue
        # Recent non-life financial flows: year columns and category rows.
        if "primes" in sheet.casefold() or "charges" in sheet.casefold() or "prestations" in sheet.casefold():
            years = [(idx + 1, year(value)) for idx, value in enumerate(matrix[0]) if year(value)]
            if not years:
                continue
            title = " ".join(text(v) for row in matrix[-2:] for v in row if v)
            if "million" not in title.casefold() and "million" not in path.stem.casefold():
                continue
            for row_no, row in enumerate(matrix[1:], 2):
                label = text(row[0]) if row else ""
                if not label or label.casefold().startswith(("total", "dont")):
                    continue
                for col, period in years:
                    if col > len(row) or not isinstance(row[col - 1], (int, float)):
                        continue
                    records.append(observation("Assurances", meta, sheet, row_no, col,
                        f"{sheet}: {label}", float(row[col - 1]), "million MAD", "annual", period,
                        {"insurance_line": label}, "flow"))
        # HCP coverage rate workbook, table by sex (the metadata twin is excluded).
        if sheet.casefold() == "data" and matrix and "sexe" in text(matrix[1][0]).casefold():
            headers = [(col, year(value)) for col, value in enumerate(matrix[1][1:], 2) if year(value)]
            if not headers:
                continue
            for row_no, row in enumerate(matrix[2:], 3):
                sex = text(row[0]) if row else ""
                if not sex:
                    continue
                for col, period in headers:
                    if col > len(row) or not isinstance(row[col - 1], (int, float)):
                        continue
                    records.append(observation("Assurances", meta, sheet, row_no, col,
                        "Assurance maladie liée à l'emploi, travailleurs salariés 15 ans et plus",
                        float(row[col - 1]), "%", "annual", period, {"sex": sex}, "rate"))
    if not records:
        return [], "Pas de série annuelle dont les unités et dimensions sont explicites; annuaires, fiches narratives, tableaux AMO redondants et classeurs de métadonnées exclus."
    return records, ""


def build(root: Path | None = None):
    return run(root or Path(__file__).resolve().parents[3], "Assurances", parse)
