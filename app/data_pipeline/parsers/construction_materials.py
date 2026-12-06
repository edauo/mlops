"""Parse the multi-row material price/index workbooks without losing cell lineage."""

from __future__ import annotations

import re
from pathlib import Path

from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from app.data_pipeline.parsers.construction_common import (
    RAW, key, normalize_region, number, source_for, text,
)

YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")
REGION_KEYS = (
    ("beni mellal khenifra", "Béni Mellal-Khénifra"),
    ("casablanca settat", "Casablanca-Settat"), ("draa tafilalet", "Drâa-Tafilalet"),
    ("fes meknes", "Fès-Meknès"), ("guelmim oued noun", "Guelmim-Oued Noun"),
    ("laayoune sakia el hamra", "Laâyoune-Sakia El Hamra"), ("marrakech safi", "Marrakech-Safi"),
    ("oriental", "Oriental"), ("rabat sale kenitra", "Rabat-Salé-Kénitra"),
    ("souss massa", "Souss-Massa"),
    ("tanger tetouan al hoceima", "Tanger-Tétouan-Al Hoceïma"),
)
SHEET_REGION_CODES = {
    "BKH": "Béni Mellal-Khénifra", "CS": "Casablanca-Settat", "DT": "Drâa-Tafilalet",
    "FM": "Fès-Meknès", "GON": "Guelmim-Oued Noun", "LSH": "Laâyoune-Sakia El Hamra",
    "MS": "Marrakech-Safi", "ORI": "Oriental", "RSK": "Rabat-Salé-Kénitra",
    "SM": "Souss-Massa", "TTAH": "Tanger-Tétouan-Al Hoceïma", "EOD": "Dakhla-Oued Ed-Dahab",
    "DOD": "Dakhla-Oued Ed-Dahab",
}
LOCALITY_NAMES = {
    "BENIMELLAL": "Béni Mellal", "FQUIHBENSALAH": "Fquih Ben Salah", "MDIQ FNIDEQ": "M'diq-Fnideq",
    "INZEGANEAITMELLOUL": "Inezgane-Aït Melloul", "SIDIIFNI": "Sidi Ifni",
    "SIDIBENNOUR": "Sidi Bennour", "ELJADIDA": "El Jadida", "AINCHKEF": "Aïn Chkef",
    "ALHAOUZ": "Al Haouz", "TANTAN": "Tan-Tan", "TANGER": "Tanger", "TETOUAN": "Tétouan",
    "FES": "Fès", "MEKNES": "Meknès", "CASA": "Casablanca", "NATIONAL": "National",
}


def region_from_title(value: str) -> str:
    title_key = key(text(value).replace("�", "e"))
    title_key = {"laeyoune sakia el hamra": "laayoune sakia el hamra",
                 "drea tafilalet": "draa tafilalet"}.get(title_key, title_key)
    if "dakhla" in title_key:
        return "Dakhla-Oued Ed-Dahab"
    if "darea tafi" in title_key:
        return "Drâa-Tafilalet"
    for normalized, label in REGION_KEYS:
        if normalized in title_key:
            return label
    if "national" in title_key:
        return "National"
    return ""


def sheet_geography(sheet_name: str, source_title: str, title: str) -> tuple[str, str, str]:
    """Return (level, region, locality) from published sheet naming conventions."""
    tokens = text(sheet_name).upper().split()
    if tokens and re.fullmatch(r"T[123]", tokens[0]):
        tokens = tokens[1:]
    tokens = [token for token in tokens if token != "PNM"]
    token = " ".join(tokens).strip()
    code = token.replace(" ", "")
    source_region = region_from_title(source_title)
    sheet_region = SHEET_REGION_CODES.get(code)
    if sheet_region:
        return "region", sheet_region, ""
    if code == "NATIONAL":
        return "national", "National", ""
    if not token:
        title_region = region_from_title(title)
        return ("region", title_region, "") if title_region else ("review", "", "")
    locality = LOCALITY_NAMES.get(token, token.title())
    if source_region in {"", "National"}:
        source_region = region_from_title(title)
    if not source_region or source_region == "National":
        # A national workbook includes region and locality sheets; recognize a regional
        # source title on the sheet before assigning a locality.
        source_region = region_from_title(title)
    return "province_or_prefecture", source_region or "", locality


def _year_columns(matrix: list[tuple], sheet_name: str) -> tuple[int, dict[int, str]]:
    candidate = None
    for row_no, row in enumerate(matrix[:12], start=1):
        years = {col: str(int(value)) for col, value in enumerate(row, start=1)
            if isinstance(value, (int, float)) and float(value).is_integer() and 1900 <= value <= 2100}
        if len(years) >= 5:
            candidate = (row_no, years)
            break
    if not candidate:
        raise ValueError(f"Ligne d'années introuvable: {sheet_name}")
    return candidate


def _indicator_info(sheet_name: str, matrix: list[tuple], year_row: int,
                    year_columns: dict[int, str]) -> tuple[str, str, str, int]:
    headings = [text(v) for v in matrix[year_row - 2]]
    title = text(matrix[0][0] if matrix and matrix[0] else "")
    title = title + " " + " ".join(value for value in headings if value)
    normalized = key(title)
    if "indice" in normalized or "indices" in normalized:
        code, measure_type, unit = "construction_material_price_index", "index", "index_points"
    elif "prix" in normalized and "dh" in normalized:
        code, measure_type, unit = "construction_material_price", "price", "DH"
    else:
        raise ValueError(f"Nature/unité de la table non certifiée: {sheet_name}: {title}")
    descriptor_cols = next((index for index, value in enumerate(headings, start=1) if value), None)
    if not descriptor_cols:
        raise ValueError(f"En-tête descriptif introuvable: {sheet_name}")
    first_year_col = min(year_columns)
    dimension_columns = first_year_col - 1
    if dimension_columns not in (3, 4):
        raise ValueError(f"Grain de table inattendu ({dimension_columns} dimensions): {sheet_name}")
    return code, measure_type, unit, dimension_columns


def parse_material_sheet(path: Path, sheet, source: dict[str, str]) -> tuple[list[dict], dict]:
    matrix = list(sheet.iter_rows(values_only=True))
    year_row, years = _year_columns(matrix, sheet.title)
    indicator_code, measure_type, default_unit, dimension_count = _indicator_info(
        sheet.title, matrix, year_row, years)
    first_year_col = min(years)
    title = text(matrix[0][0] if matrix and matrix[0] else "")
    geography_level, region, locality = sheet_geography(sheet.title, source["source_title"], title)
    if not region:
        raise ValueError(f"Région non résolue dans le titre/la métadonnée: {path.name}/{sheet.title}")
    weighting = "nouveau_panier_spnm" if "spnm" in key(title) else "panier_non_precise"
    measure_label = text(matrix[1][dimension_count] if len(matrix) > 1 and dimension_count < len(matrix[1]) else "")
    if not measure_label:
        measure_label = "Prix moyens TTC" if measure_type == "price" else "Indice des prix"
    dimensions = [""] * dimension_count
    records: list[dict] = []
    aggregate_lines = 0
    ignored_lines = 0
    for row_no, row in enumerate(matrix[year_row:], start=year_row + 1):
        label_values = [text(row[i] if i < len(row) else "") for i in range(dimension_count)]
        has_numeric = any(number(row[col - 1] if col - 1 < len(row) else None) is not None
                          for col in years)
        if not any(label_values):
            if has_numeric:
                ignored_lines += 1
            continue
        for index, value in enumerate(label_values):
            if value:
                dimensions[index] = value
                for child in range(index + 1, dimension_count):
                    dimensions[child] = ""
        # T3 contains trade, activity and product rollups in addition to product records.
        # Publish product rows only; rollups overlap with their descendants.
        if dimension_count == 3 and (not dimensions[2] or key(dimensions[1]).startswith("activite ")
                                     or key(dimensions[0]).startswith("corps ")):
            if has_numeric:
                aggregate_lines += 1
            continue
        if dimension_count == 4 and not dimensions[3]:
            if has_numeric:
                aggregate_lines += 1
            continue
        if not has_numeric:
            ignored_lines += 1
            continue
        for col, period in years.items():
            raw_value = row[col - 1] if col - 1 < len(row) else None
            value = number(raw_value)
            if value is None:
                continue
            if value < 0 or (measure_type == "index" and value <= 0):
                raise ValueError(f"Valeur hors domaine {path.name}/{sheet.title}!{get_column_letter(col)}{row_no}")
            variety = dimensions[3] if dimension_count == 4 else ""
            unit = default_unit
            if measure_type == "price":
                physical_unit = re.search(r"\(([^()]*)\)\s*$", variety)
                if physical_unit:
                    unit = f"DH/{text(physical_unit.group(1)).casefold()}"
            records.append({
                **source, "source_sheet": sheet.title, "source_row": row_no,
                "source_column": get_column_letter(col),
                "source_cell": f"{get_column_letter(col)}{row_no}",
                "period": period, "frequency": "annual",
                "base_year": "2005" if measure_type == "index" else "",
                "indicator_code": indicator_code, "indicator": f"{measure_label} — {title}",
                "indicator_label": measure_label, "measure_type": measure_type,
                "aggregation": "non_additive", "unit": unit, "value": value,
                "value_raw": str(raw_value), "geography_level": geography_level,
                "region": region, "locality": locality, "agglomeration": "", "building_type": "", "standing": "",
                "trade": dimensions[0], "activity": dimensions[1], "product": dimensions[2],
                "variety": variety, "weighting_scheme": weighting,
                "status": "CANDIDATE", "source_status": "CANDIDATE",
            })
    summary = {"resource_id": source["resource_id"], "source_file": source["source_file"],
               "sheet": sheet.title, "indicator_code": indicator_code, "region": region,
               "periods": sorted(set(years.values())), "rows": len(records),
               "overlapping_aggregate_rows_excluded": aggregate_lines,
               "blank_or_nondata_rows": ignored_lines, "unit_basis": default_unit,
               "weighting_scheme": weighting}
    return records, summary


def parse_material_workbooks(catalog: dict[str, dict[str, str]]) -> tuple[list[dict], list[dict], list[dict]]:
    outputs: list[dict] = []
    summaries: list[dict] = []
    exclusions: list[dict] = []
    seen_hashes: dict[str, str] = {}
    for path in sorted(RAW.glob("*.xlsx")):
        source = source_for(path, catalog)
        prior = seen_hashes.get(source["sha256"])
        if prior:
            exclusions.append({"resource_id": source["resource_id"], "source_file": source["source_file"],
                               "status": "DUPLICATE_FILE", "reason": f"Contenu identique à {prior}"})
            continue
        seen_hashes[source["sha256"]] = source["source_file"]
        workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for sheet in workbook.worksheets:
                # Sector indicators have a different, multi-period structure and are handled separately.
                if "indicateurs sectoriels" in key(text(sheet.cell(2, 1).value)):
                    continue
                try:
                    records, summary = parse_material_sheet(path, sheet, source)
                    outputs.extend(records)
                    summaries.append(summary)
                except ValueError as error:
                    exclusions.append({"resource_id": source["resource_id"], "source_file": source["source_file"],
                                       "sheet": sheet.title, "status": "REVIEW", "reason": str(error)})
        finally:
            workbook.close()
    return outputs, summaries, exclusions
