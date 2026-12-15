from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import unicodedata
import warnings
from collections import Counter, defaultdict
from pathlib import Path

import xlrd
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter


ROOT = Path(__file__).resolve().parents[3]
MANIFEST = ROOT / "data/raw/download_manifest.csv"
OUT = ROOT / "data/processed/sector_integration"
YEAR = re.compile(r"^(?:19|20)\d{2}$")
CAMPAIGN = re.compile(r"^((?:19|20)\d{2})\s*/\s*(?:\d{2}|(?:19|20)\d{2})[a-z]?$", re.I)


def norm(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return " ".join(text.casefold().split())


def read_manifest() -> tuple[dict[str, dict], list[dict]]:
    with MANIFEST.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    return {row["ResourceID"].lower(): row for row in rows if row.get("ResourceID")}, rows


def workbook_sheets(path: Path) -> list[tuple[str, list[list[object]]]]:
    if path.suffix.lower() == ".xlsx":
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
            try:
                return [(sheet.title, [list(row) for row in sheet.iter_rows(values_only=True)])
                        for sheet in workbook.worksheets]
            finally:
                workbook.close()
    if path.suffix.lower() == ".xls":
        workbook = xlrd.open_workbook(path, on_demand=True)
        try:
            return [(sheet.name, [sheet.row_values(i) for i in range(sheet.nrows)])
                    for sheet in workbook.sheets()]
        finally:
            workbook.release_resources()
    return []


def period_token(value: object) -> tuple[str, str] | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)) and math.isfinite(float(value)) and 1900 <= value <= 2100:
        if float(value).is_integer():
            return str(int(value)), "annual"
    text = str(value or "").strip()
    if YEAR.fullmatch(text):
        return text, "annual"
    match = CAMPAIGN.fullmatch(text)
    if match:
        return text, "campaign"
    return None


def numeric(value: object) -> float | None:
    if isinstance(value, bool) or value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value) if math.isfinite(float(value)) else None
    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if not text or text in {"-", "…", "...", "..", "ND", "N.D."}:
        return None
    if "," in text and "." not in text:
        text = text.replace(",", ".")
    try:
        result = float(text)
    except ValueError:
        return None
    return result if math.isfinite(result) else None


def infer_unit(context: str) -> str | None:
    text = norm(context)
    patterns = [
        (r"milliers?\s+de\s+tonnes", "milliers de tonnes"),
        (r"millions?\s+de\s+(?:dh|dhs|dirhams?)|\bmdhs?\b|\bmillions?\s+dh\b", "millions de MAD"),
        (r"dh\s*/\s*tonne|dirhams?\s*/\s*tonne", "MAD/tonne"),
        (r"milliers?\s+ha|milliers?\s+d[' ]hectares?", "milliers d'hectares"),
        (r"milliers?\s+de\s+qx|milliers?\s+quintaux", "milliers de quintaux"),
        (r"\bqx\s*/\s*ha\b|quintaux\s*/\s*hectare", "quintaux/hectare"),
        (r"\bkg\s*/\s*h\s*/\s*an\b|kg\s*/\s*habitant\s*/\s*an", "kg/habitant/an"),
        (r"\b(?:en\s+)?mm\b|millimetres?", "mm"),
        (r"(?:\ben\s*)?%|pour\s*cent", "%"),
        (r"\b(?:en\s+)?tonnes?\b", "tonnes"),
        (r"\b(?:en\s+)?lits?\b", "lits"),
        (r"\b(?:en\s+)?nuitees?\b", "nuitées"),
        (r"\b(?:en\s+)?milliers?\b", "milliers"),
        (r"\b(?:en\s+)?hectares?\b|\bha\b", "hectares"),
        (r"\b(?:en\s+)?arrivees?\b", "arrivées"),
        (r"\b(?:en\s+)?nombre\b|\b(effectif|nombre de)\b", "nombre"),
        (r"\b(tjb|tonnage)\b", "TJB"),
        (r"\b(pm|puissance moteur)\b", "PM"),
        (r"\bindice\b|base\s+\d{4}", "indice"),
    ]
    for pattern, unit in patterns:
        if re.search(pattern, text):
            return unit
    return None


def measure_type(label: str, unit: str) -> str:
    text = norm(label)
    if unit == "%" or any(term in text for term in ("taux", "croissance", "structure", "part ")):
        return "rate"
    if unit == "indice" or "indice" in text:
        return "index"
    if any(term in text for term in ("capacite", "flotte", "superficie", "stock", "population")) or unit in {"hectares", "milliers d'hectares"}:
        return "stock"
    if any(term in text for term in ("export", "import", "recette", "production", "vente", "depense", "consommation", "nuitee", "arrivee", "recolte")):
        return "flow"
    if unit in {"nombre", "lits", "TJB", "PM"}:
        return "stock"
    return "measure"


# Section titles of the DEPF multi-sector "Indicateurs sectoriels" dashboards.
# Those sheets are published under one data.gov.ma theme (e.g. "Agriculture et
# pêche") but stack every sector one after the other; each block must be filed
# under the Gold domain of its own section, not under the theme of the resource.
SECTION_DOMAINS = {
    "agriculture et peche": "Agriculture",
    "agriculture": "Agriculture",
    "elevage": "Agriculture",
    "peche maritime": "Agriculture",
    "mines": "Industrie",
    "industries de transformation": "Industrie",
    "energie et eau": "Energie",
    "batiment et travaux publics": "Construction",
    "transports": "Transport_Logistique",
    "tourisme": "Tourisme",
    "telecommunications": "Numerique",
    "assurances": "Assurances",
}


def section_domain(value: object) -> str | None:
    """Return the Gold domain announced by a sector section title, if any."""
    key = re.sub(r"^\d+\s*[.)\-]\s*", "", norm(value)).strip(" :.")
    return SECTION_DOMAINS.get(key)


def section_titles(matrix: list[list[object]], header_rows: set[int]) -> dict[int, tuple[str, str]]:
    """Map row index -> (title text, domain) for sector titles in a sheet.

    A title is a row whose only text is a known sector name, or a period header
    row whose first cell is that name (e.g. ``Assurances | 2005 | 2006``).
    """
    titles: dict[int, tuple[str, str]] = {}
    for r, row in enumerate(matrix):
        values = [v for v in row if v not in (None, "")]
        if not values:
            continue
        target = section_domain(values[0])
        if target and (len(values) == 1 or r in header_rows):
            titles[r] = (str(values[0]).strip(), target)
    return titles


def classify_block(titles: dict[int, tuple[str, str]], header_row: int,
                   default_domain: str) -> tuple[str, str]:
    """Domain and section title of the block whose period header is ``header_row``.

    Only sheets announcing at least two different sector domains are re-routed;
    any other sheet keeps the domain of the resource it came from.
    """
    if len({domain for _, domain in titles.values()}) < 2:
        return default_domain, ""
    previous = [r for r in titles if r <= header_row]
    if not previous:
        return default_domain, ""
    text, domain = titles[max(previous)]
    # Prefer the sector-level title over a numbered sub-section ("1. Agriculture")
    # of the same domain.
    for r in sorted(previous, reverse=True):
        if titles[r][1] != domain:
            break
        if not re.match(r"^\d", norm(titles[r][0])):
            text = titles[r][0]
    return domain, text


def cell_value(matrix: list[list[object]], row: int, col: int) -> object:
    if row < 0 or row >= len(matrix) or col < 0 or col >= len(matrix[row]):
        return None
    return matrix[row][col]


def extract_table(path: Path, sheet_name: str, matrix: list[list[object]], meta: dict,
                  domain: str) -> tuple[list[dict], list[dict], list[dict]]:
    records: list[dict] = []
    quarantine: list[dict] = []
    table_audit: list[dict] = []
    resource_id = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", path.name, re.I)
    rid = resource_id.group(0).lower() if resource_id else ""
    manifest = meta.get(rid, {})
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if manifest and manifest.get("SHA256", "").lower() != digest:
        quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                           "resource_id": rid, "reason": "raw_sha256_mismatch",
                           "details": f"calculated={digest}; manifest={manifest.get('SHA256')}"})
        return records, quarantine, table_audit
    nonempty = [i for i, row in enumerate(matrix) if any(v not in (None, "") for v in row)]
    if not nonempty:
        return records, quarantine, table_audit
    width = max((len(row) for row in matrix), default=0)
    header_rows: list[tuple[int, dict[int, tuple[str, str]]]] = []
    for r, row in enumerate(matrix):
        periods = {c: period_token(cell_value(matrix, r, c)) for c in range(width)}
        found = {c: p for c, p in periods.items() if p}
        nonempty_count = sum(value not in (None, "") for value in row)
        years = [int(value[0][:4]) for value in found.values()]
        monotonic = len(years) < 3 or all(a >= b for a, b in zip(years, years[1:])) or all(
            a <= b for a, b in zip(years, years[1:]))
        if len(found) >= 3 and nonempty_count and len(found) / nonempty_count >= 0.65 and monotonic:
            header_rows.append((r, found))
    table_audit.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                        "source_sha256": digest, "resource_id": rid,
                        "dataset_id": manifest.get("DatasetID", ""), "source_url": manifest.get("SourceURL", ""),
                        "source_status": manifest.get("Status", "unmapped"), "sheet_name": sheet_name,
                        "rows": len(matrix), "columns": width,
                        "temporal_header_rows": [r + 1 for r, _ in header_rows],
                        "temporal_data_rows": 0, "temporal_cells_expected": 0,
                        "temporal_cells_observed": 0, "blank_or_non_numeric_temporal_cells": 0})
    titles = section_titles(matrix, {r for r, _ in header_rows})
    multi_sector = len({target for _, target in titles.values()}) >= 2
    for header_index, (hrow, periods) in enumerate(header_rows):
        row_domain, section_title = classify_block(titles, hrow, domain)
        block_end = header_rows[header_index + 1][0] if header_index + 1 < len(header_rows) else len(matrix)
        section_context = ""
        for previous_row in range(hrow - 1, max(-1, hrow - 9), -1):
            values = [v for v in matrix[previous_row] if v not in (None, "")]
            if not values or any(period_token(v) for v in values):
                continue
            if all(numeric(v) is None for v in values[1:]):
                candidate = " ".join(str(v).strip() for v in values)
                if norm(candidate) not in {"moyenne", "indicateurs sectoriels"}:
                    section_context = candidate
                    break
        table_scope = ""
        for prior_row in range(hrow - 1, max(-1, hrow - 41), -1):
            first = str(cell_value(matrix, prior_row, 0) or "").strip()
            if re.match(r"(?i)^III\s*[-–]\s*\d+", first):
                table_scope = first
                break
        context = " ".join(str(cell_value(matrix, rr, cc)) for rr in range(max(0, hrow - 5), hrow + 1)
                           for cc in range(min(width, 4)) if cell_value(matrix, rr, cc) not in (None, ""))
        title = str(cell_value(matrix, 0, 0) or path.stem)
        for rr in range(max(0, hrow - 4), hrow):
            candidate = " ".join(str(v) for v in matrix[rr] if v not in (None, ""))
            if candidate:
                title += " " + candidate
        dimension_header = norm(cell_value(matrix, hrow, 0))
        dimension_aliases = {"produits", "activite / annee", "activite/annee", "destination/ annee",
                             "destination / annee", "produit / annee", "produit/ annee", "provinces",
                             "province", "nationalite", "hotels", "ville", "port d attache"}
        row_is_dimension = dimension_header in dimension_aliases
        for r in range(hrow + 1, block_end):
            row = matrix[r]
            if not any(v not in (None, "") for v in row):
                continue
            numeric_cells = [(c, numeric(cell_value(matrix, r, c))) for c in periods]
            numeric_cells = [(c, v) for c, v in numeric_cells if v is not None]
            if not numeric_cells:
                continue
            table_audit[-1]["temporal_data_rows"] += 1
            table_audit[-1]["temporal_cells_expected"] += len(periods)
            table_audit[-1]["temporal_cells_observed"] += len(numeric_cells)
            table_audit[-1]["blank_or_non_numeric_temporal_cells"] += len(periods) - len(numeric_cells)
            label_col = min((c for c in range(width) if cell_value(matrix, r, c) not in (None, "")
                             and c not in periods), default=0)
            label_value = cell_value(matrix, r, label_col)
            if isinstance(label_value, (int, float)) or label_value is None:
                label_value = title
            label = str(label_value).strip()
            local_context = f"{manifest.get('Dataset', '')} {title} {context} {label}"
            unit = infer_unit(local_context)
            if unit is None:
                for rr in range(r - 1, max(hrow, r - 60), -1):
                    prior = " ".join(str(v) for v in matrix[rr] if v not in (None, ""))
                    inferred = infer_unit(prior)
                    if inferred:
                        unit = inferred
                        break
            if unit is None:
                for c, value in numeric_cells:
                    raw_period, frequency = periods[c]
                    quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                        "resource_id": rid, "sheet_name": sheet_name, "source_cell": f"{get_column_letter(c + 1)}{r + 1}",
                        "period_label": raw_period, "indicator_label": label,
                        "value_raw": str(cell_value(matrix, r, c)), "reason": "unit_unresolved"})
                continue
            if row_is_dimension:
                indicator_label = str(manifest.get("Dataset") or title).strip()
                qualifiers = " — ".join(part for part in (table_scope, section_context)
                                         if part and norm(part) not in norm(indicator_label))
                if qualifiers:
                    indicator_label = f"{indicator_label} — {qualifiers}"
                category = label
            elif multi_sector and section_title:
                # In a multi-sector sheet the nearest text row above the header can be
                # another sector's footnote; the block's own sector title is the context.
                indicator_label = f"{section_title} — {label}" if norm(section_title) not in norm(label) else label
                category = ""
            else:
                indicator_label = f"{section_context} — {label}" if section_context and norm(section_context) not in norm(label) else label
                category = ""
            for c, value in numeric_cells:
                raw_period, frequency = periods[c]
                start_year = int((CAMPAIGN.fullmatch(raw_period) or [None, raw_period[:4]])[1][:4])
                code = re.sub(r"[^a-z0-9]+", "_", norm(f"{indicator_label} {unit}")).strip("_")[:110] or "series"
                indicator = f"{row_domain.lower()}:{code}"
                publication_status = "REVIEW" if frequency == "campaign" else "CANDIDATE"
                records.append({
                    "domain": row_domain, "source_domain": domain, "indicator_code": indicator, "indicator_label": indicator_label,
                    "measure_type": measure_type(f"{indicator_label} {manifest.get('Dataset', '')}" if row_is_dimension else label, unit), "aggregation": "non_additive",
                    "unit": unit, "frequency": frequency, "period_start": f"{start_year}-01-01",
                    "period_end": f"{start_year}-12-31" if frequency == "annual" else f"{start_year}-12-31",
                    "period_label": raw_period, "geography_key": "", "sector_key": "",
                    "category_key": f"{row_domain}:source:{dimension_header}:{norm(category)}" if category else "",
                    "category_label": category, "category_dimension": dimension_header if category else "",
                    "value": value, "value_raw": str(cell_value(matrix, r, c)),
                    "status": publication_status, "source_file": path.relative_to(ROOT).as_posix(),
                    "source_sha256": digest, "dataset_id": manifest.get("DatasetID", ""),
                    "resource_id": rid, "source_url": manifest.get("SourceURL", ""),
                    "sheet_name": sheet_name, "source_row": r + 1,
                    "source_locator": f"{sheet_name}!{get_column_letter(c + 1)}{r + 1}",
                    "source_column": get_column_letter(c + 1),
                })
    if not header_rows:
        quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                           "resource_id": rid, "reason": "no_recognized_period_header",
                           "details": "Non-series resource, metadata-only workbook, or period labels need manual review"})
    return records, quarantine, table_audit


def parse_domain(domain: str) -> dict:
    manifest, all_manifest = read_manifest()
    raw_dir = ROOT / "data/raw" / domain
    files = sorted(p for p in raw_dir.rglob("*") if p.is_file())
    records: list[dict] = []
    quarantine: list[dict] = []
    tables: list[dict] = []
    inventory: list[dict] = []
    for path in files:
        resource_match = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", path.name, re.I)
        rid = resource_match.group(0).lower() if resource_match else ""
        meta = manifest.get(rid, {})
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        inventory.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                          "source_sha256": digest, "size_bytes": path.stat().st_size,
                          "resource_id": rid, "dataset_id": meta.get("DatasetID", ""),
                          "dataset_title": meta.get("Dataset", ""), "source_url": meta.get("SourceURL", ""),
                          "source_status": meta.get("Status", "unmapped"),
                          "manifest_hash_match": str(meta.get("SHA256", "")).lower() == digest,
                          "format": path.suffix.lower()})
        if not meta:
            quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                               "resource_id": rid, "reason": "data_gov_manifest_mapping_missing"})
        if path.suffix.lower() == ".csv":
            quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                               "resource_id": rid, "reason": "reference_directory_not_economic_time_series"})
            continue
        if path.suffix.lower() not in {".xlsx", ".xls"}:
            quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                               "resource_id": rid, "reason": "unsupported_format"})
            continue
        try:
            sheets = workbook_sheets(path)
        except Exception as error:
            quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                               "resource_id": rid, "reason": "workbook_read_error",
                               "details": f"{type(error).__name__}: {error}"})
            continue
        for sheet_name, matrix in sheets:
            if rid == "c48a2803-52e4-4fde-890f-0f30cf5ad7ae" and "sectoriel" not in norm(sheet_name):
                quarantine.append({"domain": domain, "source_file": path.relative_to(ROOT).as_posix(),
                                   "resource_id": rid, "sheet_name": sheet_name,
                                   "reason": "out_of_domain_sheet",
                                   "details": "Classeur multithématique; seuls les onglets sectoriels Agriculture et pêche sont inclus"})
                continue
            parsed, rejected, audit = extract_table(path, sheet_name, matrix, manifest, domain)
            records.extend(parsed)
            quarantine.extend(rejected)
            tables.extend(audit)
    # Exact duplicate observations within a resource are dropped; conflicting duplicates are quarantined.
    seen: dict[tuple, dict] = {}
    unique: list[dict] = []
    for row in records:
        key = (row["resource_id"], row["sheet_name"], row["source_row"], row["indicator_code"], row["period_label"], row["category_label"])
        prior = seen.get(key)
        if prior is None:
            seen[key] = row
            unique.append(row)
        elif prior["value"] == row["value"]:
            quarantine.append({"domain": domain, "source_file": row["source_file"], "resource_id": row["resource_id"],
                               "reason": "duplicate_observation_exact", "source_cell": row["source_locator"]})
        else:
            prior["status"] = "REVIEW"
            row["status"] = "REVIEW"
            quarantine.append({"domain": domain, "source_file": row["source_file"], "resource_id": row["resource_id"],
                               "reason": "duplicate_observation_conflict", "source_cell": row["source_locator"]})
            unique.append(row)
    # Flag cross-resource overlaps as review metadata, preserving both source snapshots.
    overlap: dict[tuple, list[dict]] = defaultdict(list)
    for row in unique:
        overlap[(row["indicator_code"], row["unit"], row["period_label"], row["category_label"])].append(row)
    overlap_count = 0
    for items in overlap.values():
        if len(items) > 1:
            values = {item["value"] for item in items}
            if len(values) > 1:
                overlap_count += 1
                for item in items:
                    item["status"] = "REVIEW"
    # Gold-shaped rows match the existing fact/dimension contract; this is a candidate export only.
    candidates = []
    for idx, row in enumerate(unique, 1):
        candidates.append({"fact_key": hashlib.sha256(f"{row['resource_id']}|{row['source_locator']}|{row['indicator_code']}".encode()).hexdigest(),
            "domain": row["domain"], "grain_key": json.dumps([row["period_label"], row["indicator_code"], row["category_key"] or None, row["source_row"]], ensure_ascii=False),
            "period_key": f"{row['frequency']}:{row['period_label']}", "indicator_key": row["indicator_code"],
            "source_key": f"{row['resource_id']}:{row['source_sha256']}", "geography_key": row["geography_key"],
            "sector_key": row["sector_key"], "category_key": row["category_key"], "value": row["value"],
            "value_raw": row["value_raw"], "unit": row["unit"], "source_row": row["source_row"],
            "source_locator": row["source_locator"], "publication_status": row["status"]})
    expected = [r for r in all_manifest if r.get("Category") == domain]
    found_ids = {r["resource_id"] for r in inventory}
    missing = [{"domain": domain, "resource_id": r["ResourceID"], "dataset_id": r["DatasetID"],
                "dataset_title": r["Dataset"], "source_url": r["SourceURL"], "source_status": r["Status"],
                "reason": "manifest_resource_missing_from_worktree"}
               for r in expected if r.get("ResourceID", "").lower() not in found_ids]
    quarantine.extend(missing)
    return {"domain": domain, "inventory": inventory, "tables": tables, "silver": unique,
            "gold_candidates": candidates, "quarantine": quarantine, "overlap_conflicts": overlap_count,
            "manifest_resources": len(expected), "local_files": len(inventory)}


def write_domain(result: dict) -> None:
    domain = result["domain"]
    out = OUT / domain
    out.mkdir(parents=True, exist_ok=True)
    mappings = {
        "inventory.csv": result["inventory"], "sheet_audit.csv": result["tables"],
        "provenance_manifest.csv": [{key: row[key] for key in ("domain", "source_file", "source_sha256",
            "size_bytes", "resource_id", "dataset_id", "dataset_title", "source_url", "source_status",
            "manifest_hash_match")} for row in result["inventory"]],
        "silver_observations.csv": result["silver"], "gold_candidates.csv": result["gold_candidates"],
        "quarantine.csv": result["quarantine"],
    }
    for filename, rows in mappings.items():
        if not rows:
            (out / filename).write_text("", encoding="utf-8")
            continue
        fields = list(dict.fromkeys(k for row in rows for k in row))
        with (out / filename).open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(rows)
    summary = {"domain": domain, "manifest_resources": result["manifest_resources"],
               "local_files": result["local_files"], "sheets": len(result["tables"]),
               "silver_observations": len(result["silver"]),
               "candidate_observations": sum(r["publication_status"] == "CANDIDATE" for r in result["gold_candidates"]),
               "review_observations": sum(r["publication_status"] == "REVIEW" for r in result["gold_candidates"]),
               "quarantined_items": len(result["quarantine"]), "overlap_conflicts": result["overlap_conflicts"],
               "source_hash_mismatches": sum(not row["manifest_hash_match"] for row in result["inventory"]),
               "measure_types": dict(sorted(Counter(r["measure_type"] for r in result["silver"]).items())),
               "units": dict(sorted(Counter(r["unit"] for r in result["silver"]).items())),
               "frequencies": dict(sorted(Counter(r["frequency"] for r in result["silver"]).items())),
               "period_start_min": min((r["period_start"] for r in result["silver"]), default=None),
               "period_start_max": max((r["period_start"] for r in result["silver"]), default=None),
               "indicators": len({r["indicator_code"] for r in result["silver"]}),
               "temporal_cells_expected": sum(r["temporal_cells_expected"] for r in result["tables"]),
               "temporal_cells_observed": sum(r["temporal_cells_observed"] for r in result["tables"]),
               "blank_or_non_numeric_temporal_cells": sum(r["blank_or_non_numeric_temporal_cells"] for r in result["tables"]),
               "quarantine_reasons": dict(sorted(Counter(r["reason"] for r in result["quarantine"]).items()))}
    (out / "quality_report.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

