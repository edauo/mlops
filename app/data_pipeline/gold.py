"""Build the auditable Gold model from frozen local Silver and specialist outputs."""

import argparse
import asyncio
import csv
import hashlib
import json
import math
import re
import shutil
import sys
import gzip
import io
from calendar import monthrange
from datetime import date, datetime, timezone
from pathlib import Path

import asyncpg
import openpyxl
from openpyxl import load_workbook

from app.config import Settings

ROOT = Path(__file__).resolve().parents[2]
AUDIT = ROOT / "docs/jalon_02_audit_donnees/audit_exhaustif/20261204T171423Z"
CNSS = ROOT / "data/processed/lot1_cnss_consolidated/20261204_175519_621474"
HCP = ROOT / "data/processed/lot1_hcp_candidate/20261204_174117"
SILVER = ROOT / "data/processed/audit_silver/20261204T171423Z"
OUT = ROOT / "data/processed/gold"
BUILD = OUT / "build"
PATTERN = re.compile(r"^(\d{4})(?:-Q([1-4]))?(?:-(\d{2}))?$")
UUID_PATTERN = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def period(raw: str, frequency: str) -> tuple[str, date, date]:
    try:
        exact_date = date.fromisoformat(raw.strip())
    except ValueError:
        exact_date = None
    if exact_date is not None:
        if frequency and frequency not in {"daily", "monthly", "quarterly", "annual"}:
            raise ValueError(f"Fréquence incompatible avec {raw}: {frequency}")
        return f"{frequency or 'dated'}:{raw}", exact_date, exact_date
    match = PATTERN.fullmatch(raw.strip())
    if not match:
        raise ValueError(f"Période non reconnue: {raw}")
    year, quarter, month = match.groups()
    year_num = int(year)
    if quarter:
        q = int(quarter)
        start = date(year_num, (q - 1) * 3 + 1, 1)
        end = date(year_num + (q == 4), (q % 4) * 3 + 1, 1).replace(day=1)
        from datetime import timedelta
        end -= timedelta(days=1)
        key = f"quarter:{raw}"
        actual_frequency = "quarterly"
    elif month:
        from calendar import monthrange
        m = int(month)
        start = date(year_num, m, 1)
        end = date(year_num, m, monthrange(year_num, m)[1])
        key = f"monthly:{raw}"
        actual_frequency = "monthly"
    else:
        start, end = date(year_num, 1, 1), date(year_num, 12, 31)
        key = f"annual:{raw}"
        actual_frequency = "annual"
    if frequency and frequency != actual_frequency:
        raise ValueError(f"Fréquence incompatible avec {raw}: {frequency}")
    return key, start, end


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_financement_silver() -> tuple[list[dict], dict]:
    """Parse a narrow set of BAM credit stocks with explicit MDH units."""
    manifest = {r["ResourceID"]: r for r in rows(ROOT / "data/raw/download_manifest.csv")
                if r["Category"] == "Financement" and r["Status"] == "OK"}
    specs = [
        ("4253e55c-2ea3-4cfd-9161-ced6a6c4454e", "Feuil1", "credit_objet_terme", "Crédits bancaires par objet et terme"),
        ("7189e1ad-b60c-45b9-8687-6b6de7e2ccdf", "Feuil1", "patrimoine_banques", "Compte de patrimoine des banques"),
        ("1f12fbad-7387-4130-968b-1816aeac5edf", "Feuil1", "patrimoine_banques_offshore", "Compte de patrimoine des banques off-shores"),
        ("90a48123-74fb-460a-8bc3-5e0ac4f27f12", "Feuil1", "patrimoine_societes_financement", "Compte de patrimoine des sociétés de financement"),
        ("1b9e90d0-1e67-41e9-8c0a-35c69c7b5ec6", "Feuil1", "patrimoine_microcredit", "Compte de patrimoine des associations de microcrédit"),
    ]
    output: list[dict] = []
    file_summaries: dict = {}
    for resource_id, sheet_name, family, title in specs:
        meta = manifest.get(resource_id)
        if not meta:
            raise ValueError(f"Ressource Financement absente du manifeste OK: {resource_id}")
        raw_path = Path(meta["File"])
        if not raw_path.is_absolute():
            raw_path = ROOT / meta["File"].replace("\\", "/")
        elif not raw_path.is_relative_to(ROOT):
            local_path = ROOT / "data" / "raw" / "Financement" / raw_path.name
            if local_path.is_file() and sha(local_path).lower() == meta["SHA256"].lower():
                raw_path = local_path
        source_file = raw_path.relative_to(ROOT).as_posix() if raw_path.is_relative_to(ROOT) else raw_path.as_posix()
        digest = sha(raw_path)
        if digest.lower() != meta["SHA256"].lower():
            raise ValueError(f"Hash brut différent du manifeste: {resource_id}")
        workbook = load_workbook(raw_path, read_only=True, data_only=True, keep_links=False)
        if sheet_name not in workbook.sheetnames:
            raise ValueError(f"Feuille absente: {resource_id}/{sheet_name}")
        sheet = workbook[sheet_name]
        matrix = list(sheet.iter_rows(values_only=True))
        max_row = len(matrix)
        max_col = max((len(r) for r in matrix), default=0)
        cell = lambda r, c: matrix[r - 1][c - 1] if r <= max_row and c <= len(matrix[r - 1]) else None
        unit_note = str(cell(2, 1) or "").strip()
        row_options = (2, 3, 4, 5)
        unit_row = next((r for r in row_options if "encours en mdh" in str(cell(r, 1) or "").casefold()), None)
        if unit_row is None:
            raise ValueError(f"Unité non certifiée pour {resource_id}: {unit_note!r}")
        unit_note = str(cell(unit_row, 1)).strip()
        date_row = next((r for r in range(unit_row, min(unit_row + 3, max_row) + 1)
                         if any(isinstance(cell(r, c), (datetime, date))
                                for c in range(2, min(max_col, 8) + 1))), None)
        if date_row is None:
            raise ValueError(f"En-tête de dates absent après l'unité: {resource_id}")
        dates: dict[int, tuple[date, str]] = {}
        for col in range(2, max_col + 1):
            cell_value = cell(date_row, col)
            if isinstance(cell_value, datetime):
                period_date = cell_value.date()
            elif isinstance(cell_value, date):
                period_date = cell_value
            else:
                continue
            dates[col] = (period_date, f"{openpyxl.utils.get_column_letter(col)}{date_row}")
        if not dates:
            raise ValueError(f"Aucune date de référence en ligne 3: {resource_id}")
        count = 0
        month_distribution = {month: sum(1 for d, _ in dates.values() if d.month == month) for month in range(1, 13)}
        active_months = [month for month, n in month_distribution.items() if n]
        observed_frequency = "monthly" if len(active_months) > 4 else "quarterly" if len(active_months) == 4 else "semiannual"
        excluded_labels = []
        for row_no in range(date_row + 1, max_row + 1):
            label = str(cell(row_no, 1) or "").strip()
            if not label or label.startswith("("):
                continue
            if label.casefold() in {"crédit bancaire", "actif", "passif", "total"}:
                excluded_labels.append({"row": row_no, "label": label, "reason": "total_overlapping_components"})
                continue
            for col, (period_date, period_cell) in dates.items():
                value = cell(row_no, col)
                if value is None or value == "":
                    continue
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                    raise ValueError(f"Valeur inattendue {resource_id}/{sheet_name}!{openpyxl.utils.get_column_letter(col)}{row_no}")
                source_period = period_date
                normalized_period = period_date
                if observed_frequency == "quarterly" and period_date.month in {3, 6, 9, 12}:
                    normalized_period = date(period_date.year, period_date.month,
                                             monthrange(period_date.year, period_date.month)[1])
                output.append({
                    "dataset_id": meta["DatasetID"], "resource_id": resource_id,
                    "source_url": meta["SourceURL"], "source_file": source_file,
                    "source_sheet": sheet_name, "sha256": digest,
                    "source_row": row_no, "source_column": col,
                    "source_cell": f"{openpyxl.utils.get_column_letter(col)}{row_no}",
                    "period_cell": period_cell, "period": normalized_period.isoformat(),
                    "source_date_raw": source_period.isoformat(),
                    "frequency": observed_frequency, "value": float(value), "value_raw": str(value),
                    "unit": "MDH", "indicator_code": family,
                    "indicator": f"{family}:{label}", "indicator_label": label,
                    "measure_type": "stock", "aggregation": "non_additive",
                    "source_status": "CANDIDATE", "status": "CANDIDATE", "family": family,
                    "source_title": title, "unit_note": unit_note,
                })
                count += 1
        file_summaries[resource_id] = {
            "title": title, "file": source_file, "sheet": sheet_name,
            "rows": count, "date_count": len(dates),
            "first_date": min(d[0] for d in dates.values()).isoformat(),
            "last_date": max(d[0] for d in dates.values()).isoformat(),
            "unit": "MDH", "frequency": observed_frequency,
            "month_distribution": {m: n for m, n in month_distribution.items() if n},
            "excluded_rows": excluded_labels,
        }
        workbook.close()
    silver_dir = ROOT / "data/processed/financement"
    silver_dir.mkdir(parents=True, exist_ok=True)
    silver_path = silver_dir / "credit_stocks_cells.csv"
    temp_path = silver_path.with_suffix(".csv.tmp")
    with temp_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output[0]))
        writer.writeheader()
        writer.writerows(output)
    temp_path.replace(silver_path)
    report = {"silver_path": silver_path.relative_to(ROOT).as_posix(), "rows": len(output),
              "sources": file_summaries,
              "excluded_resources": [{"resource_id": "1f63c54b-b2ed-469c-8477-796b0d0ed07f",
                  "reason": "Colonnes répétées avec les mêmes mois mais valeurs différentes; aucun libellé ne distingue les deux blocs de colonnes."}],
              "scope": "Bank Al-Maghrib encours explicitement en MDH; dates natives; lignes non additives"}
    (silver_dir / "build_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return output, report


def resource_uuid(value: str) -> str:
    """Extract a complete CKAN resource UUID from a path or URL fragment."""
    match = UUID_PATTERN.search(value)
    if not match:
        raise ValueError(f"ResourceID absent du chemin source: {value}")
    return match.group(0).lower()


def source_record(row: dict, relative_file: str | None = None) -> dict:
    path = ROOT / (relative_file or row["source_file"].replace("\\", "/"))
    return {
        "source_key": f"{row['resource_id']}:{row['sha256']}",
        "dataset_id": row["dataset_id"], "resource_id": row["resource_id"],
        "source_url": row["source_url"], "file_path": str(path.relative_to(ROOT)),
        "sha256": row["sha256"], "sheet_name": row.get("source_sheet", ""),
    }


def build_records() -> tuple[list[dict], dict]:
    facts, source_by_key, indicators, geos, sectors, categories, periods = [], {}, {}, {}, {}, {}, {}

    def add(row, label, domain, dimension, value, unit, measure, aggregation, row_no,
            geography=None, sector=None, category=None, frequency="annual", definition=None):
        if row["status"] != "CANDIDATE":
            return
        if value in (None, ""):
            return
        val = float(value)
        if not (val == val and abs(val) != float("inf")):
            raise ValueError("Valeur non finie")
        pkey, pstart, pend = period(str(row["period"]), frequency)
        src = source_record(row)
        source_by_key[src["source_key"]] = src
        indicator_identity = row.get("indicator") or label
        ind_key = f"{domain}:{indicator_identity}"
        indicators[ind_key] = {
            "indicator_key": ind_key, "label": label, "domain": domain, "unit": unit,
            "definition": definition or label, "measure_type": measure, "aggregation": aggregation,
            "review_status": "CANDIDATE", "periodicity": frequency, "base_year": None,
            "geography_scope": geography["level"] if geography else "national",
            "population_scope": category["dimension_name"] if category else None,
        }
        if pkey not in periods:
            periods[pkey] = {"period_key": pkey, "frequency": frequency,
                             "starts_on": pstart, "ends_on": pend}
        geo_key = None
        if geography:
            geo_key = f"{geography['scheme']}:{geography['level']}:{geography['label']}"
            geos[geo_key] = {"geography_key": geo_key, **geography}
        sector_key = None
        if sector:
            sector_key = f"{sector['scheme']}:{sector['label']}"
            sectors[sector_key] = {"sector_key": sector_key, **sector}
        cat_key = None
        if category:
            cat_key = f"{category['scheme']}:{category['dimension_name']}:{category['label']}"
            categories[cat_key] = {"category_key": cat_key, **category}
        grain = json.dumps([pkey, ind_key, geo_key, sector_key, cat_key, row.get("source_row")], ensure_ascii=False)
        facts.append({
            "fact_key": hashlib.sha256((src["source_key"] + grain).encode()).hexdigest(),
            "domain": domain, "grain_key": grain, "period_key": pkey, "indicator_key": ind_key,
            "source_key": src["source_key"], "geography_key": geo_key,
            "sector_key": sector_key, "category_key": cat_key, "value": val,
            "value_raw": str(value), "unit": unit, "source_row": int(row_no) if row_no else None,
            "source_locator": f"{src['sheet_name']}!row {row_no}" if row_no else src["sheet_name"],
        })

    cnss_specs = [
        ("cnss_regional_candidate.csv", "CNSS", "Entreprises déclarantes affiliées à la CNSS",
         "count", "non_additive", "entreprises", lambda r: {"label": r["region"], "level": "region", "scheme": "CNSS-2022"}, None),
        ("cnss_sectorial_candidate.csv", "CNSS", "Entreprises déclarantes affiliées à la CNSS",
         "count", "non_additive", "entreprises", None, lambda r: {"label": r["sector"], "scheme": "CNSS-2022"}),
        ("cnss_national_candidate.csv", "CNSS", None, "measure", "non_additive", None, None, None),
        ("cnss_amo_regions_candidate.csv", "CNSS_AMO", None, "count", "non_additive", None,
         lambda r: {"label": r["region"], "level": "region", "scheme": "CNSS-2020"}, None),
        ("cnss_amo_ages_candidate.csv", "CNSS_AMO", None, "count", "non_additive", None, None, None),
        ("cnss_prestations_candidate.csv", "CNSS_Prestations", None, "measure", "non_additive", None, None, None),
    ]
    for filename, domain, default_label, measure, agg, default_unit, geo_fn, sector_fn in cnss_specs:
        for r in rows(CNSS / filename):
            label = default_label or r.get("indicator_original") or r.get("indicator") or r.get("prestation")
            measures = []
            if filename == "cnss_prestations_candidate.csv":
                measures = [("Bénéficiaires — " + r["prestation"], r.get("beneficiaries"), "personnes", "count")]
                if r.get("expenses_MAD"):
                    measures.append(("Dépenses — " + r["prestation"], r.get("expenses_MAD"), "MAD", "currency"))
            else:
                value = r.get("value")
                unit = default_unit or r.get("unit") or ""
                measures = [(label, value, unit, measure)]
            if filename == "cnss_national_candidate.csv":
                unit = r.get("unit") or ""
                label = f"{r.get('indicator_original') or r.get('indicator')} [{r['resource_id']}]"
                measures = [(label, r.get("value"), unit, "currency" if unit == "MAD" else "count")]
            for measure_label, value, unit, measure_type in measures:
                if value in (None, ""):
                    continue
                geo = geo_fn(r) if geo_fn and ("region" in r) else None
                sector = None
                if filename == "cnss_sectorial_candidate.csv":
                    sector = {"label": r["sector"], "scheme": r.get("sector_classification") or "CNSS-source"}
                cat = None
                for field in ("age_group", "dimension_key", "category", "prestation"):
                    if r.get(field):
                        cat = {"label": r[field], "dimension_name": field, "scheme": f"{domain}-source"}
                        break
                add(r, measure_label, domain, "source-specific", value, unit, measure_type, agg,
                    r.get("source_row"), geography=geo, sector=sector, category=cat)

    hcp_report = rows(HCP / "cleaning_report.csv")
    hcp_meta = json.loads((HCP / "metadata.json").read_text(encoding="utf-8"))
    inventory_rows = {r["resource_id"]: r for r in rows(AUDIT / "inventaire_fichiers.csv")}
    metadata_by_dataset = {}
    for dataset_id, entries in hcp_meta.items():
        metadata_by_dataset[dataset_id] = entries
    hcp_identity_checks = []
    for report in hcp_report:
        resource_id = resource_uuid(report["file"])
        file_meta = inventory_rows.get(resource_id)
        dataset_id = file_meta.get("dataset_id") if file_meta else None
        candidates = [entry for entry in metadata_by_dataset.get(dataset_id, [])
                      if entry["metadata"].get("L'indicateur") == report["indicator"]]
        metadata = candidates[0] if len(candidates) == 1 else None
        metadata_resource_id = metadata["resource_id"] if metadata else None
        metadata_inventory = inventory_rows.get(metadata_resource_id) if metadata_resource_id else None
        data_path = ROOT / report["file"].replace("\\", "/")
        data_hash_match = bool(file_meta and data_path.exists() and sha(data_path) == file_meta["sha256"])
        metadata_path = ROOT / metadata_inventory["path"] if metadata_inventory else None
        metadata_hash_match = bool(metadata_path and metadata_path.exists()
                                   and sha(metadata_path) == metadata_inventory["sha256"])
        dataset_match = bool(file_meta and metadata_inventory
                             and dataset_id == metadata_inventory["dataset_id"])
        hcp_identity_checks.append({
            "resource_id": resource_id,
            "metadata_resource_id": metadata_resource_id,
            "manifest_dataset_id": dataset_id,
            "metadata_dataset_id": next((key for key, entries in hcp_meta.items()
                                          if metadata in entries), None) if metadata else None,
            "dataset_match": dataset_match,
            "title_match": bool(metadata and metadata["metadata"].get("L'indicateur") == report["indicator"]),
            "data_hash_match": data_hash_match,
            "metadata_hash_match": metadata_hash_match,
            "status": report["status"],
        })
        checks = hcp_identity_checks[-1]
        if report["status"] != "CANDIDATE":
            continue
        if not all(checks[key] for key in ("dataset_match", "title_match", "data_hash_match", "metadata_hash_match")):
            continue
        output_path = Path(report["output_file"].replace("\\", "/"))
        if not output_path.is_absolute():
            output_path = ROOT / output_path
        rows_hcp = rows(output_path)
        unit = metadata["metadata"].get("Unité", "")
        for row in rows_hcp:
            row = {**row, "resource_id": resource_id, "status": "CANDIDATE",
                   "sha256": file_meta["sha256"], "dataset_id": dataset_id,
                   "source_url": file_meta["source_url"],
                   "source_file": report["file"].replace("\\", "/"),
                   "source_sheet": row.get("source_sheet") or "Data"}
            axes = [(key, row[key]) for key in row if key not in {
                "source_row", "period", "value", "value_raw", "indicator", "unit", "frequency",
                "base_year", "dataset_id", "resource_id", "source_url", "source_file",
                "source_sheet", "status", "sha256"} and row[key]]
            category = ({"label": " | ".join(value for _, value in axes),
                        "dimension_name": " + ".join(key for key, _ in axes),
                        "scheme": f"HCP:{resource_id}"} if axes else None)
            hcp_domain = report["category"]
            add(row, metadata["metadata"]["L'indicateur"], hcp_domain, "source-specific",
                row["value"], unit,
                "rate" if "%" in unit.upper() or "POURCENT" in unit.upper() else "index_or_count",
                "non_additive", row["source_row"], category=category,
                frequency=row["frequency"], definition=metadata["metadata"].get("Définition"))

    # Open Budget Index: explicit annual observations and labeled component
    # columns make this narrow subfamily certifiable. Duplicate resource copies
    # are excluded by selecting the canonical audit-Silver resource only.
    obi_path = (SILVER / "Finances_Publiques" /
                "aa670477469136254cf4437e6ec7edcf496e9d71a7d3f8b1156890cfab65d811" /
                "081917dca67daad2.csv")
    obi_inventory = inventory_rows.get("f9554205-dfe0-4999-b326-1807c7a44fcf")
    obi_raw = ROOT / obi_inventory["path"] if obi_inventory else None
    if obi_path.exists() and obi_inventory and obi_raw and obi_raw.exists():
        digest = sha(obi_raw)
        if digest != obi_inventory["sha256"]:
            raise ValueError("Hash source OBI différent du manifeste d’audit")
        base = {"resource_id": obi_inventory["resource_id"], "dataset_id": obi_inventory["dataset_id"],
                "source_url": obi_inventory["source_url"], "sha256": digest,
                "source_file": obi_inventory["path"], "source_sheet": "OBI_DATA", "status": "CANDIDATE"}
        columns = {
            "Open Budget Index": ("score_ouverture_budget", "Score Open Budget Index", "score (0–100)", "score"),
            "Rank": ("rang_ouverture_budget", "Rang Open Budget Index", "rang (classement source)", "rank"),
            "Supreme Audit Institution oversight": ("controle_institution_superieure_audit", "Supervision par l’institution supérieure d’audit", "score (0–100)", "score"),
            "Legislative oversight": ("controle_legislatif", "Contrôle législatif", "score (0–100)", "score"),
            "Role and Effectiveness of Oversight Institutions": ("role_efficacite_institutions_controle", "Rôle et efficacité des institutions de contrôle", "score (0–100)", "score"),
            "Public Participation in the Budget Process": ("participation_publique_processus_budgetaire", "Participation publique au processus budgétaire", "score (0–100)", "score"),
        }
        for source_row in rows(obi_path):
            if source_row.get("Pays") != "Morocco":
                continue
            for source_column, (code, label, unit, measure) in columns.items():
                value = source_row.get(source_column)
                if value in (None, ""):
                    continue
                row = {**base, "period": str(int(float(source_row["Année"]))), "frequency": "annual",
                       "indicator": code, "source_row": source_row["source_row"]}
                add(row, label, "Finances_Publiques", "source-specific", value, unit, measure,
                    "non_additive", source_row["source_row"],
                    category={"label": source_row["Pays"], "dimension_name": "country",
                              "scheme": "Open Budget Index"},
                    definition=f"{label}; colonne source {source_column}; Open Budget Index, Maroc")

    financement_rows, financement_report = build_financement_silver()
    for row in financement_rows:
        # Preserve native stock observations and their original organization
        # category; never aggregate overlapping rows or snapshots.
        category = {"label": row["indicator_label"], "dimension_name": "source_line_item",
                    "scheme": f"BAM:{row['indicator_code']}"}
        add(row, row["indicator_label"], "Financement", "source-specific", row["value"],
            row["unit"], "stock", "non_additive", row["source_row"], category=category,
            frequency=row["frequency"], definition=(f"{row['source_title']}; {row['unit_note']}; "
                f"source column {row['source_column']} at {row['period_cell']}; "
                f"native category, no aggregation; resource {row['resource_id']}"))
        facts[-1]["source_locator"] = f"{row['source_sheet']}!{row['source_cell']}"

    # Jalon 12B: normalize certified specialist deliveries into the existing
    # dimensional contract. Candidate status alone is insufficient: each row
    # must have a data.gov.ma lineage, a matching local SHA-256, a source cell,
    # a supported calendar period, a numeric finite value, and a declared unit.
    # REVIEW rows are recorded in the certification register but never passed
    # to add().
    specialist_root = ROOT / "data/processed"
    deliveries = [
        ("market", specialist_root / "market_integration", "market"),
        ("construction", specialist_root / "construction_integration" / "construction_gold_candidates.csv.gz", "construction"),
        ("sector", specialist_root / "sector_integration", "sector"),
        ("environment", specialist_root / "environment", "environment"),
    ]
    certification = []
    verified_hashes = {}
    new_fact_keys = set()
    for family, location, _ in deliveries:
        if family == "market":
            candidate_files = sorted(location.glob("*/gold_candidates.csv"))
        elif family == "construction":
            candidate_files = [location]
        elif family == "sector":
            candidate_files = sorted(location.glob("*/gold_candidates.csv"))
        else:
            candidate_files = sorted(location.glob("*/gold_candidates.csv"))
        for candidate_path in candidate_files:
            sector_provenance = {}
            if family == "sector":
                manifest_path = candidate_path.with_name("provenance_manifest.csv")
                if manifest_path.exists():
                    sector_provenance = {r["resource_id"]: r for r in rows(manifest_path)}
            opener = gzip.open if candidate_path.suffix == ".gz" else open
            with opener(candidate_path, "rt", encoding="utf-8-sig", newline="") as stream:
                for row_number, raw in enumerate(csv.DictReader(stream), start=2):
                    status = raw.get("status") or raw.get("publication_status") or "CANDIDATE"
                    reasons = []
                    if status != "CANDIDATE":
                        reasons.append("source_delivery_status_review_or_non_candidate")
                    source_key_parts = (raw.get("source_key") or "").split(":", 1)
                    resource_id = (raw.get("resource_id") or (source_key_parts[0] if source_key_parts else "")).strip()
                    provenance = sector_provenance.get(resource_id, {})
                    dataset_id = (raw.get("dataset_id") or provenance.get("dataset_id") or "").strip()
                    source_file = (raw.get("source_file") or provenance.get("source_file") or "").replace("\\", "/")
                    source_url = (raw.get("source_url") or provenance.get("source_url") or "").strip()
                    digest = (raw.get("source_sha256") or raw.get("sha256") or provenance.get("source_sha256") or
                              (source_key_parts[1] if len(source_key_parts) == 2 else "")).strip().lower()
                    source_cell = (raw.get("source_cell") or raw.get("source_locator") or "").strip()
                    label = (raw.get("indicator_label") or raw.get("indicator") or raw.get("indicator_code") or raw.get("indicator_key") or "").strip()
                    indicator_code = (raw.get("indicator_code") or raw.get("indicator_key") or raw.get("indicator") or label).strip()
                    unit = (raw.get("unit") or "").strip()
                    raw_value = (raw.get("value") or "").strip()
                    raw_period = (raw.get("period") or raw.get("period_key") or "").strip()
                    frequency = (raw.get("frequency") or (raw_period.split(":", 1)[0] if ":" in raw_period else "annual")).strip().lower()
                    if ":" in raw_period:
                        raw_period = raw_period.split(":", 1)[1]
                    if not resource_id or not dataset_id or not source_file or not source_url.startswith("https://data.gov.ma/"):
                        reasons.append("missing_or_non_official_source_identity")
                    if not re.fullmatch(r"[0-9a-f]{64}", digest):
                        reasons.append("missing_sha256")
                    if not source_cell or not label or not unit:
                        reasons.append("missing_source_cell_indicator_or_unit")
                    source_path = ROOT / source_file
                    if source_path.exists() and digest and re.fullmatch(r"[0-9a-f]{64}", digest):
                        if resource_id not in verified_hashes:
                            verified_hashes[resource_id] = sha(source_path) == digest
                        if not verified_hashes[resource_id]:
                            reasons.append("raw_source_sha256_mismatch")
                    else:
                        reasons.append("raw_source_file_missing")
                    try:
                        numeric_value = float(raw_value)
                        if not math.isfinite(numeric_value):
                            raise ValueError
                    except (TypeError, ValueError):
                        numeric_value = None
                        reasons.append("value_not_finite_numeric")
                    try:
                        pkey, _, _ = period(raw_period, frequency)
                    except (ValueError, TypeError):
                        pkey = ""
                        reasons.append("period_or_frequency_not_supported")
                    dimensions = {}
                    try:
                        dimensions = json.loads(raw.get("dimensions_json") or "{}")
                    except (TypeError, json.JSONDecodeError):
                        reasons.append("dimensions_json_invalid")
                    if not isinstance(dimensions, dict):
                        reasons.append("dimensions_json_not_object")
                        dimensions = {}
                    if family == "construction":
                        for field in ("geography_level", "region", "agglomeration", "locality", "building_type",
                                      "standing", "trade", "activity", "product", "variety", "weighting_scheme"):
                            if raw.get(field):
                                dimensions.setdefault(field, raw[field])
                    # Market and Sector already emit native Gold dimension keys;
                    # retain those values when they are not embedded in JSON.
                    for native_key, dim_name in (("geography_key", "geography"),
                                                 ("sector_key", "sector"),
                                                 ("category_key", "category")):
                        native_value = (raw.get(native_key) or "").strip()
                        if native_value and native_value.casefold() not in {"null", "none"}:
                            dimensions.setdefault(dim_name, native_value)
                    if any("campaign" in str(v).casefold() or "/" in str(v) and str(k).casefold() in {"period", "campaign"} for k, v in dimensions.items()):
                        reasons.append("non_calendar_or_ambiguous_period_dimension")
                    decision = "ACCEPTED" if not reasons else ("REVIEW" if status == "REVIEW" else "REJECTED")
                    certification.append({"family": family, "domain": raw.get("domain", ""), "candidate_file": candidate_path.relative_to(ROOT).as_posix(),
                        "candidate_row": row_number, "resource_id": resource_id, "source_cell": source_cell,
                        "indicator": label, "period": raw_period, "unit": unit, "value": raw_value,
                        "source_status": status, "decision": decision, "reasons": ";".join(dict.fromkeys(reasons))})
                    if decision != "ACCEPTED":
                        continue
                    domain = (raw.get("domain") or family).strip()
                    geo = None
                    sector = None
                    category = None
                    for key in ("geography", "region", "locality", "agglomeration", "province", "city"):
                        if dimensions.get(key):
                            geo = {"label": str(dimensions.pop(key)), "level": key, "scheme": raw.get("geography_scheme") or f"{domain}:source"}
                            break
                    for key in ("sector", "activity"):
                        if dimensions.get(key):
                            sector = {"label": str(dimensions.pop(key)), "scheme": raw.get("sector_scheme") or f"{domain}:source"}
                            break
                    if dimensions:
                        category = {"label": json.dumps(dimensions, ensure_ascii=False, sort_keys=True),
                                    "dimension_name": "source_dimensions", "scheme": f"{domain}:{resource_id}"}
                    adapted = {"status": "CANDIDATE", "period": raw_period, "frequency": frequency,
                        "resource_id": resource_id, "dataset_id": dataset_id, "source_url": source_url,
                        "source_file": source_file, "source_sheet": raw.get("source_sheet") or "",
                        "sha256": digest, "source_row": raw.get("source_row"), "indicator": indicator_code}
                    src = source_record(adapted)
                    source_by_key[src["source_key"]] = src
                    measure = raw.get("measure_type") or "measure"
                    aggregation = raw.get("aggregation") or "non_additive"
                    add(adapted, label, domain, "specialist-adapted", numeric_value, unit, measure, aggregation,
                        raw.get("source_row"), geography=geo, sector=sector, category=category,
                        frequency=frequency, definition=raw.get("definition") or label)
                    if facts:
                        fact = facts[-1]
                        fact["source_locator"] = source_cell
                        # Keep parser-supplied provenance and measure semantics in the indicator dimension.
                        indicators[fact["indicator_key"]]["measure_type"] = measure
                        indicators[fact["indicator_key"]]["aggregation"] = aggregation
                        new_fact_keys.add(fact["fact_key"])

    if certification:
        cert_path = specialist_root / "gold" / "certification_register.csv"
        cert_path.parent.mkdir(parents=True, exist_ok=True)
        with cert_path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(certification[0]))
            writer.writeheader()
            writer.writerows(certification)
        docs_register = ROOT / "docs/jalon_12_consolidation/certification_register.csv.gz"
        with docs_register.open("wb") as binary_stream:
            with gzip.GzipFile(fileobj=binary_stream, mode="wb", mtime=0, compresslevel=9) as compressed:
                with io.TextIOWrapper(compressed, encoding="utf-8", newline="", write_through=True) as stream:
                    writer = csv.DictWriter(stream, fieldnames=list(certification[0]))
                    writer.writeheader()
                    writer.writerows(certification)

    metadata_sources = {}
    for source in source_by_key.values():
        metadata_sources[source["source_key"]] = source
    return facts, {"sources": list(source_by_key.values()), "indicators": list(indicators.values()),
                   "geographies": list(geos.values()), "sectors": list(sectors.values()),
                   "categories": list(categories.values()), "periods": list(periods.values()),
                   "silver": metadata_sources,
                    "financement_parser_report": financement_report,
                    "specialist_certification": {"candidates_examined": len(certification),
                        "accepted": sum(r["decision"] == "ACCEPTED" for r in certification),
                        "rejected": sum(r["decision"] == "REJECTED" for r in certification),
                        "review": sum(r["decision"] == "REVIEW" for r in certification),
                        "new_fact_keys": len(new_fact_keys), "register": "data/processed/gold/certification_register.csv"},
                   "hcp_identity_checks": hcp_identity_checks,
                   "exclusions": [{"exclusion_key": f"hcp:{check['resource_id']}:{check['status'].lower()}",
                       "artifact": "lot1_hcp_candidate/20261204_174117",
                       "source_resource_id": check["resource_id"],
                       "reason": ("Série HCP classée REVIEW; anomalies de cellules ou sémantiques non résolues" if check["status"] == "REVIEW" else
                                  "Identité HCP non certifiée: DatasetID, titre ou hash brut discordant"),
                       "disposition": "quarantaine; non publié"}
                       for check in hcp_identity_checks
                       if check["status"] != "CANDIDATE" or not (check["dataset_match"] and check["title_match"] and check["data_hash_match"] and check["metadata_hash_match"])]}


def silver_inventory() -> list[dict]:
    inventory = rows(AUDIT / "inventaire_feuilles.csv")
    output = []
    for r in inventory:
        path = ROOT / r["silver_path"].replace("\\", "/") if r.get("silver_path") else None
        count = 0
        if path and path.exists():
            with path.open(encoding="utf-8-sig", newline="") as stream:
                count = max(sum(1 for _ in csv.reader(stream)) - 1, 0)
        status = "staging_only" if r["status"] == "SILVER" else "excluded"
        output.append({"table_id": r["table_id"], "domain": r["logical_category"],
            "source_file": r["source_file"], "sheet_name": r["sheet"],
            "source_sha256": r["source_sha256"], "resource_id": r["resource_id"] or None,
            "dataset_id": r["dataset_id"] or None, "source_url": r["source_url"] or None,
            "silver_path": r["silver_path"] or None, "row_count": count,
            "parse_status": r["status"], "publication_status": status,
            "exclusion_reason": "Structure parsée sans certification du grain, des unités, périodes et clés métier" if status == "staging_only" else r["decision_reason"]})
    return output


def write_local_catalog(facts: list[dict], dims: dict, inventory: list[dict]) -> dict:
    BUILD.mkdir(parents=True, exist_ok=True)
    exports = {
        "fact_observation.csv": facts,
        "dim_source.csv": dims["sources"], "dim_indicator.csv": dims["indicators"],
        "dim_period.csv": dims["periods"], "dim_geography.csv": dims["geographies"],
        "dim_sector.csv": dims["sectors"], "dim_category.csv": dims["categories"],
        "stg_silver_inventory.csv": inventory,
        "exclusion.csv": dims["exclusions"],
    }
    counts = {}
    for name, records in exports.items():
        path = BUILD / name
        if records:
            temp_path = path.with_suffix(path.suffix + ".tmp")
            with temp_path.open("w", encoding="utf-8", newline="") as stream:
                writer = csv.DictWriter(stream, fieldnames=list(records[0]))
                writer.writeheader()
                for record in records:
                    writer.writerow({k: json.dumps(v, ensure_ascii=False, default=str) if isinstance(v, (dict, list)) else v for k, v in record.items()})
            temp_path.replace(path)
        else:
            temp_path = path.with_suffix(path.suffix + ".tmp")
            temp_path.write_text("", encoding="utf-8")
            temp_path.replace(path)
        counts[name] = len(records)
    shutil.copy2(ROOT / "infrastructure/migrations/004_gold.sql", BUILD / "004_gold.sql")
    (BUILD / "queries.sql").write_bytes((ROOT / "docs/jalon_10_data_modeling/queries.sql").read_bytes())
    (BUILD / "data_dictionary.json").write_text(json.dumps({
        "fact_observation": {"grain": "source resource + source row + period + indicator + original dimensions",
            "fields": {key: ("value" if key == "value" else "source lineage or dimensional key") for key in facts[0]}},
        "dimensions": {name: list(records[0]) if records else [] for name, records in {
            "dim_source": dims["sources"], "dim_indicator": dims["indicators"],
            "dim_period": dims["periods"], "dim_geography": dims["geographies"],
            "dim_sector": dims["sectors"], "dim_category": dims["categories"]}.items()},
        "stg_silver_inventory": list(inventory[0]) if inventory else [],
        "published_contract": "gold.v_observation; candidate status only; native grain, unit, frequency and scheme required for comparison"
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    audit_files = rows(AUDIT / "inventaire_fichiers.csv")
    raw_files = [r for r in audit_files if r["path"].startswith("data/raw/")]
    hcp_checks = dims["hcp_identity_checks"]
    indicator_by_key = {item["indicator_key"]: item for item in dims["indicators"]}
    review_published = sum(indicator_by_key[row["indicator_key"]]["review_status"] != "CANDIDATE" for row in facts)
    domain_coverage = {}
    for domain in sorted({item["domain"] for item in inventory}):
        subset = [item for item in inventory if item["domain"] == domain]
        domain_coverage[domain] = {
            "tables": len(subset),
            "silver_tables": sum(item["parse_status"] == "SILVER" for item in subset),
            "silver_rows": sum(item["row_count"] for item in subset),
            "published_facts": sum(row["domain"] == domain for row in facts),
            "publication": "published_specialist" if any(row["domain"] == domain for row in facts) else "staging_or_quarantine",
        }
    financing_count = sum(row["domain"] == "Financement" for row in facts)
    if financing_count:
        domain_coverage.setdefault("Financement", {"tables": 0, "silver_tables": 0, "silver_rows": 0,
            "published_facts": financing_count, "publication": "published_specialist"})
        domain_coverage["Financement"]["published_facts"] = financing_count
        domain_coverage["Financement"]["specialist_sources"] = len(dims["financement_parser_report"]["sources"])
        domain_coverage["Financement"]["specialist_silver_rows"] = dims["financement_parser_report"]["rows"]
    source_keys = {item["source_key"] for item in dims["sources"]}
    indicator_keys = {item["indicator_key"] for item in dims["indicators"]}
    period_keys = {item["period_key"] for item in dims["periods"]}
    geography_keys = {item["geography_key"] for item in dims["geographies"]}
    sector_keys = {item["sector_key"] for item in dims["sectors"]}
    category_keys = {item["category_key"] for item in dims["categories"]}
    duplicate_grains = len(facts) - len({(item["source_key"], item["grain_key"]) for item in facts})
    orphan_sources = sum(item["source_key"] not in source_keys for item in facts)
    grain_digest = hashlib.sha256("\n".join(sorted(item["fact_key"] for item in facts)).encode("utf-8")).hexdigest()
    coverage_path = OUT / "coverage.json"
    coverage_tmp = coverage_path.with_suffix(".json.tmp")
    coverage_tmp.write_text(json.dumps({
        "raw_files": len(raw_files),
        "raw_hashes_match_audit": sum(r["manifest_hash_matches"] == "true" for r in raw_files),
        "silver_table_count": sum(r["parse_status"] == "SILVER" for r in inventory),
        "quarantine_table_count": sum(r["parse_status"] == "QUARANTINE" for r in inventory),
        "empty_table_count": sum(r["parse_status"] == "EMPTY" for r in inventory),
        "metadata_table_count": sum(r["parse_status"] == "METADATA" for r in inventory),
        "silver_rows": sum(r["row_count"] for r in inventory), "hcp_series_audit": hcp_checks,
        "domain_coverage": domain_coverage,
        "published_domains": {domain: sum(row["domain"] == domain for row in facts)
                               for domain in sorted({row["domain"] for row in facts})},
        "notes": "20 source themes; HCP identity requires ResourceID plus DatasetID, title and raw SHA-256 concordance."
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    coverage_tmp.replace(coverage_path)
    input_fingerprint_files = [ROOT / row["path"] for row in raw_files]
    input_fingerprint_files += [ROOT / row["silver_path"].replace("\\", "/")
                                for row in rows(AUDIT / "inventaire_feuilles.csv") if row.get("silver_path")]
    # Fingerprint every delivered candidate and its parser-level lineage map so
    # the integrated snapshot can be rebuilt from the exact specialist outputs.
    for pattern in (
        "data/processed/market_integration/**/gold_candidates.csv",
        "data/processed/market_integration/**/gold_dimensions.json",
        "data/processed/market_integration/**/sha256_manifest.csv",
        "data/processed/sector_integration/**/gold_candidates.csv",
        "data/processed/sector_integration/**/provenance_manifest.csv",
        "data/processed/environment/**/gold_candidates.csv",
        "data/processed/environment/**/manifest.json",
        "data/processed/construction_integration/construction_gold_candidates.csv.gz",
        "data/processed/construction_integration/provenance_manifest.jsonl",
    ):
        input_fingerprint_files.extend(ROOT.glob(pattern))
    input_fingerprint = hashlib.sha256("\n".join(
        f"{path.relative_to(ROOT).as_posix()}:{sha(path)}"
        for path in sorted(input_fingerprint_files) if path.exists()
    ).encode("utf-8")).hexdigest()
    (BUILD / "input_fingerprint.sha256").write_text(input_fingerprint + "\n", encoding="ascii")
    schema_migrations = {
        path.name: sha(path)
        for path in sorted((ROOT / "infrastructure/migrations").glob("*.sql"))
    }
    schema_fingerprint = hashlib.sha256(json.dumps(
        schema_migrations, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")).hexdigest()
    build_provenance = {
        "gold_builder_sha256": sha(ROOT / "app/data_pipeline/gold.py"),
        "gold_schema_sha256": schema_fingerprint,
        "gold_schema_migrations": schema_migrations,
        "dependency_lock_sha256": sha(ROOT / "requirements-win-py314.lock"),
        "python_version": sys.version.split()[0],
    }
    (BUILD / "build_provenance.json").write_text(
        json.dumps(build_provenance, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validation = {"duplicate_grains": duplicate_grains, "orphan_sources": orphan_sources,
                  "review_published": review_published, "units_missing": sum(not row["unit"] for row in facts),
                  "orphan_indicators": sum(row["indicator_key"] not in indicator_keys for row in facts),
                  "orphan_periods": sum(row["period_key"] not in period_keys for row in facts),
                  "orphan_geographies": sum(row["geography_key"] is not None and row["geography_key"] not in geography_keys for row in facts),
                  "orphan_sectors": sum(row["sector_key"] is not None and row["sector_key"] not in sector_keys for row in facts),
                  "orphan_categories": sum(row["category_key"] is not None and row["category_key"] not in category_keys for row in facts),
                  "fact_key_sha256": grain_digest}
    local_report = {
        "run_status": "local_build_complete_database_not_loaded",
        "published_facts": len(facts), "sources": len(dims["sources"]),
        "dimensions": {name: len(dims[name]) for name in
                       ("indicators", "periods", "geographies", "sectors", "categories")},
        "silver_tables": sum(item["parse_status"] == "SILVER" for item in inventory),
        "silver_rows": sum(item["row_count"] for item in inventory),
        "specialist_silver_rows": dims["financement_parser_report"]["rows"],
        "coverage": domain_coverage, "validation": validation,
        "financement": dims["financement_parser_report"],
        "hcp_identity_matches": sum(check["dataset_match"] and check["title_match"]
            and check["data_hash_match"] and check["metadata_hash_match"] for check in hcp_checks),
        "hcp_candidate_series_published": sum(check["status"] == "CANDIDATE" for check in hcp_checks
            if check["dataset_match"] and check["title_match"] and check["data_hash_match"] and check["metadata_hash_match"]),
        "hcp_review_series_quarantined": sum(check["status"] == "REVIEW" for check in hcp_checks),
        "raw_and_silver_input_fingerprint_sha256": input_fingerprint,
        "build_provenance": build_provenance,
        "fact_keys_sha256": grain_digest,
    }
    for report_path in (OUT / "build_report.json", BUILD / "build_report.json"):
        report_tmp = report_path.with_suffix(".json.tmp")
        report_tmp.write_text(json.dumps(local_report, ensure_ascii=False, indent=2), encoding="utf-8")
        report_tmp.replace(report_path)
    return {"tables": counts, "dimensions": {k: len(v) for k, v in dims.items() if k not in {"silver", "exclusions"}},
        "published_facts": len(facts), "financement": dims["financement_parser_report"],
            "silver_inventory_tables": len(inventory),
            "silver_rows": sum(r["row_count"] for r in inventory),
            "excluded_hcp_series": sum(check["status"] != "CANDIDATE" or not (check["dataset_match"] and check["title_match"] and check["data_hash_match"] and check["metadata_hash_match"]) for check in dims["hcp_identity_checks"]),
            "review_hcp_series": sum(check["status"] == "REVIEW" for check in dims["hcp_identity_checks"]),
            "cnss_review_rows": 26, "source_files_raw": 317,
            "hcp_identity_matches": sum(check["dataset_match"] and check["title_match"] and check["data_hash_match"] and check["metadata_hash_match"] and check["metadata_hash_match"] for check in hcp_checks),
            "hcp_identity_unresolved": sum(not (check["dataset_match"] and check["title_match"] and check["data_hash_match"] and check["metadata_hash_match"]) for check in hcp_checks),
            "hcp_published_series": sum(check["status"] == "CANDIDATE" and check["dataset_match"] and check["title_match"] and check["data_hash_match"] and check["metadata_hash_match"] for check in hcp_checks),
            "validation": validation}


async def load() -> dict:
    facts, dims = build_records()
    inventory = silver_inventory()
    offline_report = write_local_catalog(facts, dims, inventory)
    conn = await asyncpg.connect(**Settings().admin_database_parameters(), timeout=10)
    try:
        async with conn.transaction():
            # Replace only the isolated Gold schema; application schemas and source artifacts are untouched.
            for table in ("fact_observation", "dim_source", "dim_indicator", "dim_period", "dim_geography", "dim_sector", "dim_category", "stg_silver_inventory", "exclusion"):
                await conn.execute(f"TRUNCATE gold.{table} CASCADE")
            records_by_table = (
                ("dim_source", dims["sources"]), ("dim_indicator", dims["indicators"]),
                ("dim_period", dims["periods"]), ("dim_geography", dims["geographies"]),
                ("dim_sector", [{"sector_key": r["sector_key"], "label": r["label"], "scheme": r["scheme"]} for r in dims["sectors"]]),
                ("dim_category", [{"category_key": r["category_key"], "label": r["label"], "dimension_name": r["dimension_name"], "scheme": r["scheme"]} for r in dims["categories"]]),
                ("fact_observation", facts), ("stg_silver_inventory", inventory),
                ("exclusion", dims["exclusions"]))
            for table, records in records_by_table:
                if records:
                    cols = list(records[0])
                    await conn.copy_records_to_table(table, schema_name="gold", records=[tuple(r[c] for c in cols) for r in records], columns=cols)
        checks = {
            "fact_count": await conn.fetchval("SELECT count(*) FROM gold.fact_observation"),
            "duplicate_grains": await conn.fetchval("SELECT count(*) FROM (SELECT source_key, grain_key FROM gold.fact_observation GROUP BY 1,2 HAVING count(*)>1) x"),
            "orphan_sources": await conn.fetchval("SELECT count(*) FROM gold.fact_observation f LEFT JOIN gold.dim_source s USING(source_key) WHERE s.source_key IS NULL"),
            "review_published": await conn.fetchval("SELECT count(*) FROM gold.v_observation WHERE review_status <> 'CANDIDATE'"),
            "silver_rows": await conn.fetchval("SELECT coalesce(sum(row_count),0) FROM gold.stg_silver_inventory"),
            "silver_tables": await conn.fetchval("SELECT count(*) FROM gold.stg_silver_inventory WHERE parse_status='SILVER'"),
            "domains": await conn.fetch("SELECT domain, count(*) AS n FROM gold.fact_observation GROUP BY domain ORDER BY domain"),
        }
        if checks["duplicate_grains"] or checks["orphan_sources"] or checks["review_published"]:
            raise RuntimeError(f"Contrôle Gold en échec: {checks}")
        OUT.mkdir(parents=True, exist_ok=True)
        report = {**offline_report, **checks, "domains": [dict(r) for r in checks["domains"]],
                  "dimensions": {k: len(v) for k, v in dims.items() if k != "silver"},
                  "review_excluded": sum(1 for p in HCP.glob("review/**/*.csv")),
                  "excluded_artifacts": dims["exclusions"],
                  "domain_coverage": json.loads((OUT / "coverage.json").read_text(encoding="utf-8"))["domain_coverage"],
                  "generated_at": datetime.now(timezone.utc).isoformat()}
        (OUT / "run_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        (OUT / "build" / "run_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return report
    finally:
        await conn.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.run:
        result = asyncio.run(load())
    else:
        fact_rows, dimensions = build_records()
        result = write_local_catalog(fact_rows, dimensions, silver_inventory())
        result["database_load"] = "not requested; run with --run"
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))
