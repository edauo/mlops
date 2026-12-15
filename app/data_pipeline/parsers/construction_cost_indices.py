"""Parse official semicolon-delimited construction cost and index series."""

from __future__ import annotations

import csv
import re
from pathlib import Path

from app.data_pipeline.parsers.construction_common import (
    RAW,
    key,
    normalize_region,
    number,
    source_for,
    text,
)

YEAR_RE = re.compile(r"^(?:19|20)\d{2}$")


def _region_from_header(header: str) -> str:
    normalized = key(text(header).replace("�", "e"))
    normalized = {"laeyoune sakia el hamra": "laayoune sakia el hamra",
                  "drea tafilalet": "draa tafilalet"}.get(normalized, normalized)
    for region_key, region_label in (
        ("beni mellal khenifra", "Béni Mellal-Khénifra"),
        ("casablanca settat", "Casablanca-Settat"),
        ("draa tafilalet", "Drâa-Tafilalet"),
        ("fes meknes", "Fès-Meknès"),
        ("guelmim oued noun", "Guelmim-Oued Noun"),
        ("laayoune sakia el hamra", "Laâyoune-Sakia El Hamra"),
        ("marrakech safi", "Marrakech-Safi"), ("oriental", "Oriental"),
        ("rabat sale kenitra", "Rabat-Salé-Kénitra"), ("souss massa", "Souss-Massa"),
        ("tanger tetouan al hoceima", "Tanger-Tétouan-Al Hoceïma"),
        ("dakhla oued ed dahab", "Dakhla-Oued Ed-Dahab"),
    ):
        if region_key in normalized:
            return region_label
    return ""


def parse_cost_index_csv(path: Path, catalog: dict[str, dict[str, str]]) -> tuple[list[dict], list[dict]]:
    source = source_for(path, catalog)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.reader(stream, delimiter=";")
        header = next(reader, None)
        if not header or len(header) != 6:
            raise ValueError(f"Schéma CSV inattendu: {path.name}")
        header = [text(col) for col in header]
        dimension_headers = [key(value) for value in header]
        if dimension_headers[:5] != ["agglomeration", "type", "standing", "corps de metier", "annee"] and \
           dimension_headers[:5] != ["region", "type", "standing", "corps de metier", "annee"]:
            raise ValueError(f"En-têtes non reconnus: {path.name}: {header}")
        location_level = "region" if dimension_headers[0] == "region" else "agglomeration"
        area_from_label = _region_from_header(header[5]) or _region_from_header(source["source_title"])
        is_index = "indice" in key(header[5]) or "indices" in key(header[5])
        code = "construction_cost_index" if is_index else "construction_building_cost"
        unit = "index_points" if is_index else "DH"
        base_year = "2017" if is_index else ""
        records = []
        anomalies = []
        for line_no, values in enumerate(reader, start=2):
            if len(values) != 6:
                raise ValueError(f"Nombre de colonnes incorrect {path.name}:{line_no}")
            raw_values = [text(value) for value in values]
            if not any(raw_values):
                continue
            if not YEAR_RE.fullmatch(raw_values[4]):
                raise ValueError(f"Période annuelle invalide {path.name}:{line_no}: {raw_values[4]!r}")
            value = number(raw_values[5])
            if value is None:
                if raw_values[5]:
                    anomalies.append({"type": "SOURCE_MISSING_VALUE", "resource_id": source["resource_id"],
                                      "source_file": source["source_file"], "source_sheet": "CSV",
                                      "source_cell": f"F{line_no}", "value_raw": raw_values[5]})
                continue
            if value < 0 or (is_index and value == 0):
                anomalies.append({"type": "VALUE_OUT_OF_DOMAIN", "resource_id": source["resource_id"],
                                  "source_file": source["source_file"], "source_sheet": "CSV",
                                  "source_cell": f"F{line_no}", "value_raw": raw_values[5],
                                  "reason": "Un indice ne peut pas être nul" if is_index else "Coût négatif"})
                continue
            area = normalize_region(raw_values[0]) if location_level == "region" else text(raw_values[0]).title()
            region = area if location_level == "region" else area_from_label
            if not region:
                raise ValueError(f"Région non identifiée {path.name}:{line_no}")
            records.append({
                **source, "source_sheet": "CSV", "source_row": line_no,
                "source_column": "F", "source_cell": f"F{line_no}",
                "period": raw_values[4], "frequency": "annual", "base_year": base_year,
                "indicator_code": code, "indicator": header[5], "indicator_label": header[5],
                "measure_type": "index" if is_index else "cost",
                "aggregation": "non_additive", "unit": unit, "value": value,
                "value_raw": raw_values[5], "geography_level": location_level,
                "region": region, "agglomeration": area if location_level == "agglomeration" else "",
                "locality": area if location_level == "agglomeration" else "",
                "building_type": raw_values[1], "standing": raw_values[2],
                "trade": raw_values[3], "activity": "", "product": "", "variety": "",
                "weighting_scheme": "", "status": "CANDIDATE",
                "source_status": "CANDIDATE",
            })
    return records, anomalies


def parse_cost_index_files(catalog: dict[str, dict[str, str]]) -> tuple[list[dict], list[dict]]:
    outputs: list[dict] = []
    exclusions: list[dict] = []
    seen_hashes: dict[str, str] = {}
    for path in sorted(RAW.glob("*.csv")):
        source = source_for(path, catalog)
        previous = seen_hashes.get(source["sha256"])
        if previous:
            exclusions.append({"resource_id": source["resource_id"], "source_file": source["source_file"],
                               "status": "DUPLICATE_FILE", "reason": f"Contenu identique à {previous}"})
            continue
        seen_hashes[source["sha256"]] = source["source_file"]
        parsed, anomalies = parse_cost_index_csv(path, catalog)
        outputs.extend(parsed)
        exclusions.extend(anomalies)
    return outputs, exclusions
