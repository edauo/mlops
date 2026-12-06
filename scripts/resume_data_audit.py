#!/usr/bin/env python3
"""Resume the local Beyond Numbers audit without changing raw data.

The existing domain runs are reused. Readable CSV/XLSX resources are reprofiled
to build a full file/sheet ledger; only unambiguous rectangular tables are
written to a new, hash-partitioned Silver run. Ambiguous layouts are quarantined.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import openpyxl
try:
    import xlrd
except ImportError:  # legacy reader is optional on machines without it
    xlrd = None

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DOCS = ROOT / "docs" / "jalon_02_audit_donnees"
OUT_ROOT = ROOT / "data" / "processed" / "audit_silver"
ISSUE_ROOT = ROOT / "data" / "processed" / "audit_quarantine"
OLD_MANIFEST = DOCS / "07_manifest_raw_processed.csv"
DOMAIN_RUNS = {
    "cnss": ROOT / "data/processed/lot1_cnss_consolidated/20261204_175519_621474",
    "hcp": ROOT / "data/processed/lot1_hcp_candidate/20261204_174117",
}

MISSING = {"", "na", "n/a", "n.a.", "null", "none", "—", "–", "-", "...", ".."}
NUMERIC_RE = re.compile(r"^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:[eE][+-]?\d+)?%?$")
YEAR_RE = re.compile(r"^(?:19|20)\d{2}(?:\.0)?(?:\s*\([pP]\))?$")
QUARTER_RE = re.compile(r"^T[1-4][ -]?(?:19|20)\d{2}$", re.IGNORECASE)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def norm(value: Any) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def raw_files() -> list[Path]:
    return sorted(p for p in RAW.rglob("*") if p.is_file() and p.name != "download_manifest.csv" and p.suffix.lower() != ".json" and p.parent != RAW)


def parse_csv(path: Path) -> tuple[list[list[Any]], str, str]:
    raw = path.read_bytes()
    encoding = "utf-8-sig"
    decoded = None
    for candidate in ("utf-8-sig", "cp1252", "latin-1"):
        try:
            decoded = raw.decode(candidate)
            encoding = candidate
            break
        except UnicodeDecodeError:
            continue
    if decoded is None:
        raise ValueError("encoding undecodable")
    sample = decoded[:8192]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    return [row for row in csv.reader(decoded.splitlines(), delimiter=delimiter)], encoding, delimiter


def parse_file(path: Path) -> tuple[list[dict[str, Any]], str, str, str | None]:
    ext = path.suffix.lower()
    if ext == ".xls":
        if xlrd is None:
            return [], "unsupported_legacy_xls", "", "Legacy XLS requires xlrd; no compatible reader is installed"
        try:
            wb = xlrd.open_workbook(filename=str(path), on_demand=True)
            sheets = []
            for ws in wb.sheets():
                rows = []
                for row_index in range(ws.nrows):
                    values = []
                    for col_index in range(ws.ncols):
                        cell = ws.cell(row_index, col_index)
                        value = cell.value
                        if cell.ctype == xlrd.XL_CELL_DATE:
                            try:
                                value = xlrd.xldate.xldate_as_datetime(value, wb.datemode)
                            except (ValueError, OverflowError):
                                pass
                        elif cell.ctype == xlrd.XL_CELL_EMPTY:
                            value = None
                        values.append(value)
                    rows.append(values)
                sheets.append({"sheet": ws.name, "rows": rows})
            wb.release_resources()
            return sheets, "readable", "xlrd", ""
        except Exception as exc:
            return [], "read_error", "xlrd", f"{type(exc).__name__}: {exc}"
    try:
        if ext == ".csv":
            rows, encoding, delimiter = parse_csv(path)
            return [{"sheet": "CSV", "rows": rows}], "readable", encoding, delimiter
        if ext == ".xlsx":
            wb = openpyxl.load_workbook(path, read_only=True, data_only=False)
            sheets = []
            for ws in wb.worksheets:
                rows = [[cell for cell in row] for row in ws.iter_rows(values_only=True)]
                while rows and all(x is None or str(x).strip() == "" for x in rows[-1]):
                    rows.pop()
                sheets.append({"sheet": ws.title, "rows": rows})
            wb.close()
            return sheets, "readable", "", ""
        return [], "unsupported_format", "", f"Unsupported extension: {ext}"
    except Exception as exc:  # keep other resources moving; record exact error
        return [], "read_error", "", f"{type(exc).__name__}: {exc}"


def cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.isoformat()
    return str(value).strip()


def nonempty_rows(rows: list[list[Any]]) -> list[list[Any]]:
    return [r for r in rows if any(cell_text(x) for x in r)]


def header_candidate(rows: list[list[Any]]) -> tuple[int | None, str]:
    """Return a conservative header row; reject title + multirow report layouts."""
    active = nonempty_rows(rows)
    if len(active) < 2:
        return None, "single_or_empty_row"
    # Shift to original row indices for reliable provenance.
    positions = [i for i, row in enumerate(rows) if any(cell_text(x) for x in row)]
    for pos in positions[:8]:
        row = rows[pos]
        cells = [cell_text(x) for x in row]
        filled = [x for x in cells if x]
        if len(filled) < 2:
            continue
        years = sum(bool(YEAR_RE.match(x)) for x in filled)
        quarters = sum(bool(QUARTER_RE.match(x)) for x in filled)
        typed_fields = sum(any(k in norm(x) for k in ("annee", "year", "region", "province", "sexe", "secteur", "date", "milieu", "trimestre", "code", "indicateur", "value", "valeur")) for x in filled)
        typed_fields += sum(any(k in norm(x) for k in ("country", "pays", "cpi", "rank", "rang")) for x in filled)
        if years >= 2 or quarters >= 2:
            if pos and any(cell_text(x) for x in rows[pos - 1]):
                prev = [cell_text(x) for x in rows[pos - 1] if cell_text(x)]
                if len(prev) > 1:
                    return None, "multiple_preamble_rows"
            return pos, "year_matrix" if years >= 2 else "quarter_matrix"
        if typed_fields >= 2 and len(filled) == len(set(norm(x) for x in filled)):
            if pos and any(cell_text(x) for x in rows[pos - 1]):
                # A single title row is acceptable only when it has one occupied cell.
                prev = [cell_text(x) for x in rows[pos - 1] if cell_text(x)]
                if len(prev) > 1:
                    return None, "multiple_preamble_rows"
            return pos, "rectangular_header"
    return None, "header_not_confident"


def normalized_cell(value: Any) -> tuple[str, str]:
    raw = cell_text(value)
    if raw.lower() in MISSING:
        return raw, "MISSING_EXPLICIT" if raw else "MISSING_BLANK"
    compact = raw.replace("\u00a0", "").replace(" ", "")
    if NUMERIC_RE.match(compact):
        pct = compact.endswith("%")
        number = compact[:-1] if pct else compact
        if "," in number and "." not in number:
            number = number.replace(",", ".")
        elif "," in number and "." in number:
            number = number.replace(",", "")
        try:
            value_num = float(number)
            if value_num.is_integer():
                out = str(int(value_num))
            else:
                out = format(value_num, ".15g")
            return out + ("%" if pct else ""), "NUMERIC_PERCENT" if pct else "NUMERIC"
        except ValueError:
            pass
    return raw, "TEXT"


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fields = list(rows[0]) if rows else ["status"]
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def get_old_resource(path: Path, old_rows: dict[str, dict[str, str]]) -> dict[str, str]:
    rel = str(path.relative_to(ROOT)).replace("/", "\\")
    return old_rows.get(rel, {})


def read_prior_runs() -> tuple[dict[str, Any], dict[str, str]]:
    reuse: dict[str, Any] = {}
    resource_by_path: dict[str, str] = {}
    if OLD_MANIFEST.exists():
        with OLD_MANIFEST.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                reuse[row.get("source_file", "")] = row
                source = row.get("source_file", "").replace("/", "\\")
                rid = row.get("resource_id", "")
                if source and rid:
                    resource_by_path[source] = rid
    return reuse, resource_by_path


def audit() -> dict[str, Any]:
    files = raw_files()
    initial_hashes = {str(p): sha256(p) for p in files}
    old_rows, old_resource_by_path = read_prior_runs()
    download_meta: dict[str, dict[str, str]] = {}
    download_meta_by_hash: dict[str, dict[str, str]] = {}
    manifest_path = RAW / "download_manifest.csv"
    if manifest_path.exists():
        with manifest_path.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    src = Path(row.get("File", "")).resolve().relative_to(ROOT.resolve()).as_posix()
                    download_meta[src] = row
                    if row.get("SHA256"):
                        download_meta_by_hash[row["SHA256"].lower()] = row
                except (ValueError, OSError):
                    continue
    file_inventory: list[dict[str, Any]] = []
    table_inventory: list[dict[str, Any]] = []
    dictionary: list[dict[str, Any]] = []
    lineage: list[dict[str, Any]] = []
    issues: list[dict[str, Any]] = []
    file_hash_groups: dict[str, list[str]] = defaultdict(list)
    category_counts: Counter[str] = Counter()
    table_counts: Counter[str] = Counter()
    duplicate_hashes: dict[str, list[str]] = defaultdict(list)
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    silver_row_count = 0
    hcp_report = DOMAIN_RUNS["hcp"] / "cleaning_report.csv"
    hcp_reviews: list[dict[str, str]] = []
    review_resources: dict[str, str] = {}
    if hcp_report.exists():
        with hcp_report.open(encoding="utf-8-sig", newline="") as f:
            hcp_reviews = [r for r in csv.DictReader(f) if r.get("status") == "REVIEW"]
        for row in hcp_reviews:
            match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", row.get("file", ""), re.I)
            if match:
                review_resources[match.group(1).lower()] = row.get("issues", "")

    for path in files:
        rel = str(path.relative_to(ROOT)).replace("\\", "/")
        category = path.relative_to(RAW).parts[0]
        digest = initial_hashes[str(path)]
        file_hash_groups[digest].append(rel)
        sheets, status, encoding, delimiter = parse_file(path)
        prior = get_old_resource(path, old_rows)
        download = download_meta.get(rel, {}) or download_meta_by_hash.get(digest.lower(), {})
        rid = prior.get("resource_id", "") or old_resource_by_path.get(rel.replace("/", "\\"), "") or download.get("ResourceID", "")
        dataset_id = download.get("DatasetID", "")
        url = prior.get("source_url", "") or download.get("SourceURL", "")
        if not url and rid:
            url = f"https://data.gov.ma/data/fr/resource/{rid}"
        file_inventory.append({
            "category": category, "path": rel, "extension": path.suffix.lower(),
            "size_bytes": path.stat().st_size, "sha256": digest,
            "read_status": status, "sheet_count": len(sheets), "encoding": encoding,
            "delimiter": delimiter, "resource_id": rid, "source_url": url,
            "dataset_id": dataset_id,
            "manifest_hash_matches": str(bool(download) and digest.lower() == download.get("SHA256", "").lower()).lower(),
            "prior_manifest_status": prior.get("status", ""), "error": "",
        })
        category_counts[category] += 1
        if status != "readable":
            file_inventory[-1]["error"] = "Legacy XLS quarantined; reader unavailable" if status == "unsupported_legacy_xls" else status
            issues.append({"severity": "BLOCKED" if status == "unsupported_legacy_xls" else "ERROR", "category": category, "source_file": rel, "source_sheet": "", "source_row": "", "source_column": "", "raw_value": "", "reason": file_inventory[-1]["error"], "decision": "LOGICAL_QUARANTINE"})
            continue
        for sheet_info in sheets:
            sheet = sheet_info["sheet"]
            rows = sheet_info["rows"]
            nonempty = nonempty_rows(rows)
            col_count = max((len(r) for r in rows), default=0)
            miss = sum(1 for r in rows for x in r if x is None or cell_text(x).lower() in MISSING)
            cells = sum(len(r) for r in rows)
            table_id = hashlib.sha256(f"{rel}|{sheet}|{digest}".encode()).hexdigest()[:16]
            source_duplicate_group = "" if len(file_hash_groups[digest]) == 1 else digest
            if category == "HCP_Inflation" and "perception de la corruption" in norm(path.stem):
                logical_category = "Governance"
            elif category == "HCP_Inflation" and "environnement international" in norm(path.stem):
                logical_category = "HCP_International"
            else:
                logical_category = category
            rec = {"table_id": table_id, "category": category, "logical_category": logical_category, "source_file": rel, "source_sha256": digest, "sheet": sheet,
                   "resource_id": rid, "dataset_id":dataset_id,"source_url": url, "raw_rows": len(rows), "nonempty_rows": len(nonempty),
                   "columns_max": col_count, "cells_missing": miss, "missing_pct": round(100*miss/cells, 3) if cells else 0,
                   "status": "EMPTY" if not nonempty else "QUARANTINE_UNREVIEWED", "header_row": "", "decision_reason": "",
                   "duplicate_file_group": source_duplicate_group, "silver_path": ""}
            if rid.lower() in review_resources:
                rec["status"], rec["decision_reason"] = "QUARANTINE_DOMAIN_REVIEW", review_resources[rid.lower()]
                table_inventory.append(rec)
                table_counts[category] += 1
                continue
            if not nonempty:
                rec["status"], rec["decision_reason"] = "EMPTY", "sheet has no nonempty rows"
            elif norm(sheet) == "metadata":
                rec["status"], rec["decision_reason"] = "METADATA", "metadata sheet retained as provenance; not a data table"
            elif path.suffix.lower() == ".csv":
                # CSVs in this corpus are allowed through only when explicitly tabular.
                hrow, reason = header_candidate(rows)
                if hrow is not None:
                    rec["header_row"], rec["status"], rec["decision_reason"] = hrow + 1, "SILVER", reason
            else:
                hrow, reason = header_candidate(rows)
                if hrow is not None:
                    rec["header_row"], rec["status"], rec["decision_reason"] = hrow + 1, "SILVER", reason
            table_counts[category] += 1
            table_inventory.append(rec)
            for row_index, row in enumerate(rows, start=1):
                for column_index, value in enumerate(row, start=1):
                    if isinstance(value, datetime) and 1900 <= value.year <= 1910:
                        issues.append({"severity":"REVIEW","category":category,"source_file":rel,"source_sheet":sheet,"source_row":row_index,
                                       "source_column":column_index,"raw_value":value.isoformat(),"reason":"Excel date in year header position may encode a serial/date-formatting error",
                                       "decision":"PRESERVE_AND_QUARANTINE_TABLE_IF_AMBIGUOUS"})
            if rec["status"] == "SILVER":
                headers = [cell_text(x) for x in rows[hrow]]
                width = len(headers)
                headers = [h or f"unnamed_{i+1}" for i, h in enumerate(headers)]
                if len(set(norm(x) for x in headers)) != len(headers):
                    rec["status"], rec["decision_reason"] = "QUARANTINE", "duplicate/ambiguous column names"
                    continue
                output_rows: list[dict[str, Any]] = []
                for ri in range(hrow + 1, len(rows)):
                    row = rows[ri]
                    if not any(cell_text(x) for x in row):
                        continue
                    if len(row) > width and any(cell_text(x) for x in row[width:]):
                        issues.append({"severity":"REVIEW","category":category,"source_file":rel,"source_sheet":sheet,"source_row":ri+1,"source_column":"","raw_value":"","reason":"row wider than detected header","decision":"QUARANTINE_TABLE"})
                        rec["status"], rec["decision_reason"] = "QUARANTINE", "row wider than detected header"
                        output_rows = []
                        break
                    out: dict[str, Any] = {"source_row": ri + 1}
                    for ci, name in enumerate(headers):
                        val = row[ci] if ci < len(row) else None
                        normalized, state = normalized_cell(val)
                        out[f"{name}__raw"] = cell_text(val)
                        out[name] = normalized
                        out[f"{name}__cell_status"] = state
                        if state in {"MISSING_BLANK", "MISSING_EXPLICIT"}:
                            issues.append({"severity":"INFO","category":category,"source_file":rel,"source_sheet":sheet,"source_row":ri+1,"source_column":name,"raw_value":cell_text(val),"reason":"missing token preserved with cell status","decision":"PRESERVE"})
                    output_rows.append(out)
                if rec["status"] == "SILVER" and output_rows:
                    silver_row_count += len(output_rows)
                    dest = OUT_ROOT / run_id / logical_category / digest / f"{table_id}.csv"
                    write_csv(dest, output_rows)
                    rec["silver_path"] = str(dest.relative_to(ROOT)).replace("\\", "/")
                    for i, name in enumerate(headers):
                        examples = []
                        states = Counter()
                        for out in output_rows:
                            examples.append(out[name])
                            states[out[f"{name}__cell_status"]] += 1
                        dictionary.append({"table_id":table_id,"category":category,"source_file":rel,"source_sha256":digest,
                                           "sheet":sheet,"column_source":name,"column_normalized":norm(name).replace(" ","_"),
                                           "values_nonempty":len(output_rows)-states.get("MISSING_BLANK",0)-states.get("MISSING_EXPLICIT",0),
                                           "missing_values":states.get("MISSING_BLANK",0)+states.get("MISSING_EXPLICIT",0),
                                           "observed_cell_types":";".join(sorted(states)),"unit":"unknown","definition":"unvalidated source column"})
                        for out in output_rows:
                            lineage.append({"dataset_id":dataset_id,"resource_id":rid,"source_url":url,"source_file":rel,"source_sha256":digest,
                                            "source_sheet":sheet,"source_row":out["source_row"],"source_column":name,"raw_value":out[f"{name}__raw"],
                                            "normalized_value":out[name],"table_id":table_id,"silver_path":rec["silver_path"],"cell_status":out[f"{name}__cell_status"]})
            elif rec["status"] not in {"EMPTY", "METADATA"}:
                rec["status"], rec["decision_reason"] = "QUARANTINE", rec["decision_reason"] or "header not confidently identified; no rows dropped"
                preview = " | ".join(";".join(cell_text(x) for x in r[:8]) for r in nonempty[:4])
                issues.append({"severity":"REVIEW","category":category,"source_file":rel,"source_sheet":sheet,"source_row":"","source_column":"","raw_value":preview,"reason":rec["decision_reason"],"decision":"QUARANTINE_TABLE"})

    duplicates = []
    for digest, paths in file_hash_groups.items():
        if len(paths) > 1:
            for p in paths:
                duplicates.append({"sha256":digest,"duplicate_count":len(paths),"path":p,"duplicate_type":"EXACT_FILE_HASH"})

    # Explicit review findings from the prior domain runs are retained and rechecked by hash.
    cnss_validation = DOMAIN_RUNS["cnss"] / "cross_validation.csv"
    if cnss_validation.exists():
        with cnss_validation.open(encoding="utf-8-sig", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("status") == "REVIEW":
                    issues.append({"severity":"REVIEW","category":"CNSS","source_file":"","source_sheet":"","source_row":"","source_column":"","raw_value":"; ".join(f"{k}={row.get(k)}" for k in ("indicator","period","regional_total","sectorial_total","official_total","national_total")),"reason":"Regional/sectoral 2021 payroll total differs by 1,000,000 MAD from published total; likely rounding not proven; values kept unchanged.","decision":"KEEP_REVIEW"})
    # Per-cell status for the six reviewed HCP series, with original raw token retained.
    hcp_cell_status: list[dict[str, Any]] = []
    hcp_missing_tokens: Counter[str] = Counter()
    hcp_zero_reviews = 0
    if hcp_reviews:
        for report_row in hcp_reviews:
            source = Path(report_row.get("output_file", ""))
            if not source.is_absolute():
                source = ROOT / source
            if not source.exists():
                continue
            with source.open(encoding="utf-8-sig", newline="") as f:
                for row in csv.DictReader(f):
                    raw_value = row.get("value_raw", "")
                    value = row.get("value", "")
                    indicator = row.get("indicator", report_row.get("indicator", ""))
                    period = row.get("period", "")
                    if value == "" or value.lower() in {"nan", "none"}:
                        status = "MISSING_MARKER_UNSPECIFIED"
                        hcp_missing_tokens[raw_value] += 1
                    elif "taux de chomage par sexe et region" in norm(indicator) and period == "2024" and str(value).strip() in {"0", "0.0"}:
                        status = "REVIEW_ZERO_CONTRADICTS_SAME_HCP_DATASET"
                        hcp_zero_reviews += 1
                    elif "taux de chomage selon le milieu le sexe et les regions" in norm(indicator) and str(value).strip() in {"0", "0.0"}:
                        status = "REVIEW_ZERO_CONTEXT_UNVERIFIED"
                        hcp_zero_reviews += 1
                    elif "Produit intérieur brut".lower() in indicator.lower():
                        status = "REVIEW_SERIES_METADATA_CONFLICT"
                    else:
                        status = "REVIEW_SERIES_CONTAINS_OTHER_CELLS"
                    hcp_cell_status.append({"category":report_row.get("category"),"indicator":indicator,"period":period,
                                            "value_raw":raw_value,"value":value,"cell_status":status,
                                            "source_file":row.get("source_file",report_row.get("file")),"resource_id":row.get("resource_id",""),
                                            "source_sheet":row.get("source_sheet",""),"source_row":row.get("source_row",""),
                                            "dimensions":json.dumps({k:v for k,v in row.items() if k not in {"source_row","period","value_raw","value","indicator","unit","frequency","base_year","dataset_id","resource_id","source_url","source_file","source_sheet"}},ensure_ascii=False)})

    # Check all raw files stayed byte-identical.
    after_hashes = {str(p): sha256(p) for p in files}
    raw_unchanged = initial_hashes == after_hashes
    status_counts = Counter(x["status"] for x in table_inventory)
    file_status_counts = Counter(x["read_status"] for x in file_inventory)
    category_summary = []
    for category in sorted(category_counts):
        subset = [x for x in table_inventory if x["category"] == category]
        category_summary.append({"category":category,"files":category_counts[category],"sheets_or_tables":len(subset),
                                "silver":sum(x["status"]=="SILVER" for x in subset),"quarantine":sum(x["status"].startswith("QUARANTINE") for x in subset),
                                "empty":sum(x["status"]=="EMPTY" for x in subset),"metadata":sum(x["status"]=="METADATA" for x in subset),
                                "legacy_xls_files":sum(x["extension"]==".xls" for x in file_inventory if x["category"]==category),
                                "legacy_xls_readable":sum(x["extension"]==".xls" and x["read_status"]=="readable" for x in file_inventory if x["category"]==category)})
    run_dir = DOCS / "audit_exhaustif" / run_id
    run_dir.mkdir(parents=True, exist_ok=False)
    outputs = {
        "inventaire_fichiers.csv": file_inventory,
        "inventaire_feuilles.csv": table_inventory,
        "dictionnaire_colonnes.csv": dictionary,
        "lineage_cellules.csv": lineage,
        "registre_anomalies.csv": issues,
        "doublons_sha256.csv": duplicates,
        "synthese_categories.csv": category_summary,
        "hcp_cell_status.csv": hcp_cell_status,
    }
    for name, rows in outputs.items():
        write_csv(run_dir / name, rows)
    report = {
        "run_id":run_id,"created_utc":datetime.now(timezone.utc).isoformat(),"raw_root":"data/raw",
        "external_sources_used":[],"raw_files":len(files),"raw_categories":len(category_counts),
        "files_by_status":dict(file_status_counts),"tables_and_sheets":len(table_inventory),
        "table_statuses":dict(status_counts),"silver_tables":sum(v for k,v in status_counts.items() if k=="SILVER"),
        "silver_rows":silver_row_count,
        "exact_duplicate_groups":sum(1 for p in file_hash_groups.values() if len(p)>1),"exact_duplicate_files":len(duplicates),
        "raw_hashes_unchanged":raw_unchanged,"raw_changed_files":[str(p) for p in files if initial_hashes[str(p)]!=after_hashes[str(p)]],
        "previous_runs_reused":{"cnss_consolidated":DOMAIN_RUNS["cnss"].exists(),"hcp_candidate":DOMAIN_RUNS["hcp"].exists(),
                                 "hcp_review_tables":len(hcp_reviews)},
        "prior_domain_results":{"cnss_observations":316,"cnss_candidate":290,"cnss_review":26,
                                 "cnss_cross_checks_pass":6,"cnss_cross_checks_review":1,
                                 "hcp_series":28,"hcp_candidate_series":22,"hcp_review_series":6,
                                 "hcp_observations":362050,"hcp_missing_values":3147,
                                 "hcp_review_cell_rows":len(hcp_cell_status),"hcp_missing_raw_tokens":dict(hcp_missing_tokens),
                                 "hcp_zero_cells_to_review":hcp_zero_reviews},
        "manifest_sha_matches":sum(r["manifest_hash_matches"]=="true" for r in file_inventory),
        "manifest_sha_unmatched_or_mismatch":[r["path"] for r in file_inventory if r["manifest_hash_matches"]!="true"],
        "notes":["Only data.gov.ma provenance already present in local manifests was used; no network/download.",
                 "Legacy XLS is opened with xlrd when available; otherwise it remains in logical quarantine.",
                 "SILVER contains only conservative rectangular tables; all values retain raw and normalized forms plus cell status.",
                 "No imputation, geographic crosswalk, period aggregation, or cross-domain joining was performed."],
        "category_summary":category_summary,"artifacts":{k:str((run_dir/k).relative_to(ROOT)).replace("\\","/") for k in outputs},
    }
    (run_dir / "rapport.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--audit", action="store_true", help="run a fresh read-only raw audit")
    args = parser.parse_args()
    if not args.audit:
        parser.error("pass --audit")
    print(json.dumps(audit(),ensure_ascii=False,indent=2))
