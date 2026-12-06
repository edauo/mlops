"""Parser for current public university enrolment counts."""

from pathlib import Path

from app.data_pipeline.parsers._common import observation, run, text


def parse(path: Path, meta: dict, sheets_found):
    records = []
    for sheet, matrix in sheets_found:
        if not matrix or len(matrix) < 4:
            continue
        header_index = next((i for i, row in enumerate(matrix[:10])
                             if len(row) > 6 and "universit" in text(row[0]).casefold()
                             and "etablissement" in text(row[1]).casefold()), None)
        if header_index is None:
            continue
        header = matrix[header_index]
        if "effectif" not in text(header[3]).casefold() or "etudiant" not in text(header[3]).casefold():
            return [], "En-tête d'effectifs étudiants différent du schéma attendu."
        for row_no, row in enumerate(matrix[header_index + 1:], header_index + 2):
            university, institution = text(row[0]), text(row[1]) if len(row) > 1 else ""
            city = text(row[6]) if len(row) > 6 else ""
            value = row[3] if len(row) > 3 else None
            if not institution or not isinstance(value, (int, float)) or value < 0:
                continue
            records.append(observation("Education", meta, sheet, row_no, 4,
                "Étudiants inscrits dans les établissements universitaires publics",
                float(value), "étudiants", "academic_year", "2023/2024",
                {"university": university, "institution": institution, "city": city}, "count",
                issue="Période académique non convertible en période annuelle Gold sans convention explicite"))
    if not records:
        return [], "Ressource hors série d'effectifs universitaires exploitable; listes d'établissements, anciennes adresses et comptes nationaux FBCF exclus du domaine éducation."
    return records, ""


def build(root: Path | None = None):
    return run(root or Path(__file__).resolve().parents[3], "Education", parse)
