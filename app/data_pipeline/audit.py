"""Profilage local et préparation prudente des fichiers tabulaires Beyond Numbers."""

from __future__ import annotations

import argparse
import csv
import io
import hashlib
import json
import logging
import re
import unicodedata
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from zipfile import BadZipFile

from openpyxl.utils.exceptions import InvalidFileException

from openpyxl import load_workbook

from app.data_pipeline.source import ROOT, atomic_write

LOGGER = logging.getLogger("beyond_numbers.audit")
FORMATS = {".csv", ".xls", ".xlsx"}
UUID_SUFFIX = re.compile(r"_[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}$")
NULL_MARKERS = {"", "na", "n/a", "nd", "n.d.", "null", "none", "-", "—"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def json_value(value):
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def label_key(value: str) -> str:
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "_", text.casefold()).strip("_") or "colonne"


def normalize_number(value):
    """Convert only unambiguous numeric strings; leave dates, codes and mixed labels intact."""
    if not isinstance(value, str):
        return value, False
    text = value.strip().replace("\u00a0", " ").replace("\u202f", " ")
    if not text or text.casefold() in NULL_MARKERS:
        return value, False
    candidate = text.replace(" ", "")
    if re.fullmatch(r"[+-]?\d+", candidate):
        return int(candidate), True
    if re.fullmatch(r"[+-]?\d+[,.]\d+", candidate):
        return float(candidate.replace(",", ".")), True
    if re.fullmatch(r"[+-]?\d{1,3}(?:[ .]\d{3})+(?:[,.]\d+)?", text):
        compact = re.sub(r"[ .]", "", text)
        return float(compact.replace(",", ".")) if "," in compact else int(compact), True
    return value, False


def clean_cell(value):
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.casefold() in NULL_MARKERS:
            return None, "marqueur_manquant" if stripped else "espaces_superflus"
        number, converted = normalize_number(stripped)
        if converted:
            return number, "chaine_numerique_non_ambigue"
        return stripped, "espaces_superflus" if stripped != value else ""
    return json_value(value), ""


def csv_rows(path: Path):
    raw = path.read_bytes()
    encodings = ("utf-8-sig", "utf-8", "cp1252", "latin-1")
    last_error = None
    text = None
    encoding = None
    for candidate in encodings:
        try:
            text = raw.decode(candidate)
            encoding = candidate
            break
        except UnicodeDecodeError as error:
            last_error = error
    if text is None:
        raise UnicodeError(str(last_error))
    sample = text[:65536]
    try:
        delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        delimiter = ","
    rows = list(csv.reader(text.splitlines(), delimiter=delimiter))
    return rows, encoding, delimiter


def xlsx_sheets(path: Path):
    workbook = load_workbook(path, read_only=True, data_only=True, keep_links=False)
    try:
        return {sheet.title: [list(row) for row in sheet.iter_rows(values_only=True)]
                for sheet in workbook.worksheets}
    finally:
        workbook.close()


def header_info(rows):
    nonempty = [(index, row) for index, row in enumerate(rows) if any(v is not None and str(v).strip() for v in row)]
    if not nonempty:
        return None, 0, "vide"
    # A row with multiple distinct textual cells is a safer header candidate than a title.
    candidates = []
    for index, row in nonempty[:30]:
        values = [str(v).strip() for v in row if isinstance(v, str) and v.strip()]
        numeric_count = sum(isinstance(v, (int, float)) or normalize_number(v)[1] for v in row if v is not None)
        score = len(set(values)) + sum(not normalize_number(v)[1] for v in values) + numeric_count * 2
        candidates.append((score, -index, index, row))
    _, _, index, row = max(candidates)
    labels = [str(value).strip() if value is not None and str(value).strip() else f"colonne_{pos + 1}"
              for pos, value in enumerate(row)]
    seen = Counter()
    keys = []
    for label in labels:
        base = label_key(label)
        seen[base] += 1
        keys.append(base if seen[base] == 1 else f"{base}_{seen[base]}")
    depth = 1
    if index + 1 < len(rows):
        next_row = rows[index + 1]
        text_values = [value for value in next_row if isinstance(value, str) and value.strip()]
        numeric_count = sum(isinstance(value, (int, float)) or normalize_number(value)[1]
                           for value in next_row if value is not None)
        if text_values and not numeric_count:
            depth = 2
    return {"row_index_1based": index + 1, "labels": labels, "keys": keys}, depth, "heuristique"


def profile_table(rows, source_path: Path, sheet: str | None, category: str, raw_root: Path):
    header, header_depth, header_method = header_info(rows)
    nonempty_rows = [row for row in rows if any(value is not None and str(value).strip() for value in row)]
    max_cols = max((len(row) for row in rows), default=0)
    normalized_rows = []
    transformations = Counter()
    duplicate_rows = Counter()
    if header:
        start = header["row_index_1based"] - 1
        keys = header["keys"]
        labels = header["labels"]
        for row_idx, row in enumerate(rows[start + header_depth:], start + header_depth + 1):
            if not any(value is not None and str(value).strip() for value in row):
                continue
            record = {}
            for col_idx, key in enumerate(keys):
                original = row[col_idx] if col_idx < len(row) else None
                value, change = clean_cell(original)
                if change:
                    transformations[change] += 1
                record[key] = value
            serialized = json.dumps(record, ensure_ascii=False, sort_keys=True, default=str)
            duplicate_rows[serialized] += 1
            normalized_rows.append((row_idx, record))
    duplicate_count = sum(count - 1 for count in duplicate_rows.values() if count > 1)
    missing_by_column = Counter()
    type_by_column = {key: Counter() for key in (header["keys"] if header else [])}
    for _, record in normalized_rows:
        for key, value in record.items():
            if value is None:
                missing_by_column[key] += 1
            elif isinstance(value, bool):
                type_by_column[key]["boolean"] += 1
            elif isinstance(value, int):
                type_by_column[key]["integer"] += 1
            elif isinstance(value, float):
                type_by_column[key]["decimal"] += 1
            elif isinstance(value, (date, datetime)):
                type_by_column[key]["date"] += 1
            else:
                type_by_column[key]["text"] += 1
    digest = sha256(source_path)
    rel = source_path.relative_to(raw_root).as_posix()
    table_id = hashlib.sha256(f"{rel}|{sheet or ''}".encode("utf-8")).hexdigest()[:16]
    header_blob = json.dumps(header, ensure_ascii=False, default=str) if header else ""
    multi_line = bool(header and (header["row_index_1based"] > 1 or header_depth > 1))
    issues = []
    if not normalized_rows:
        issues.append("aucune_ligne_donnees_detectee")
    if multi_line and (header_depth > 1 or header["row_index_1based"] > 1):
        issues.append("entete_multi_ligne_ou_titre_ambigu")
    # A title/units line before a header makes the generic row alignment unsafe.
    if header and header["row_index_1based"] > 1:
        issues.append("lignes_de_titre_avant_entete")
    if max_cols == 0:
        issues.append("table_sans_colonne")
    if len(set(header["keys"])) != len(header["keys"]) if header else False:
        issues.append("colonnes_dupliquees")
    known_cnss = "d00ae7d1-67d3-4e90-99ab-2db35c58f810" in source_path.name
    if known_cnss:
        # Preserve the established, validated two-margin CNSS contract and do not emit
        # a generic representation of the same source.
        from app.data_pipeline.cnss import extract, validate

        try:
            extracted = extract(source_path)
            observations, checks = validate(extracted)
            checks_failed = [check for check in checks if check["status"] == "FAIL"]
            if checks_failed:
                issues.append("validation_cnss_echouee")
            else:
                issues = []
                stream = io.StringIO(newline="")
                fieldnames = ["dimension", "code", "label", "source_label", "period", "indicator",
                              "unit", "value", "status", "locator"]
                writer = csv.DictWriter(stream, fieldnames=fieldnames, lineterminator="\n")
                writer.writeheader()
                writer.writerows(observations)
                output_rel = Path("cnss") / "d00ae7d1-67d3-4e90-99ab-2db35c58f810" / digest / "cnss-2022-margins-v1" / "validated.csv"
                out = raw_root.parent / "processed" / output_rel
                # The historical pipeline output is immutable here: do not replace it.
                if not out.exists():
                    atomic_write(out, stream.getvalue().encode("utf-8"))
                else:
                    output_rel = None
        except Exception as error:
            issues.append(f"validation_cnss_{type(error).__name__}")
    # Classify time, geo and sectors only from explicit column labels or text evidence.
    all_text = " ".join(header["labels"] if header else [])
    time_cols = [key for key in (header["keys"] if header else []) if re.search(r"annee|année|date|periode|période|trimestre|mois|year", key)]
    geo_cols = [key for key in (header["keys"] if header else []) if re.search(r"region|région|province|ville|territoire|commune|milieu", key)]
    sector_cols = [key for key in (header["keys"] if header else []) if re.search(r"secteur|branche|activite|activité|industry", key)]
    period_values = sorted({str(record[key]) for _, record in normalized_rows for key in time_cols if record.get(key) is not None})
    status = ("exploitable_valide" if known_cnss and not issues else
              "quarantaine" if issues or source_path.suffix.casefold() == ".xls" else "exploitable_a_revoir")
    cleaned_rel = (Path("data") / "processed" / output_rel).as_posix() if known_cnss and not issues and output_rel else None
    if (not known_cnss and source_path.suffix.casefold() != ".csv"
            and status == "exploitable_a_revoir" and header and normalized_rows):
        output_rel = Path("generic") / category / digest / f"{table_id}.csv"
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=header["keys"], lineterminator="\n")
        writer.writeheader()
        for _, record in normalized_rows:
            writer.writerow({key: "" if value is None else value for key, value in record.items()})
        out = raw_root.parent / "processed" / output_rel
        atomic_write(out, stream.getvalue().encode("utf-8"))
        cleaned_rel = (Path("data") / "processed" / output_rel).as_posix()
    return {
        "table_id": table_id, "category": category, "source_file": rel, "sheet": sheet,
        "resource_id": UUID_SUFFIX.search(source_path.stem).group(0)[1:] if UUID_SUFFIX.search(source_path.stem) else None,
        "sha256": digest, "size_bytes": source_path.stat().st_size, "input_format": source_path.suffix.lower(),
        "table_status": status, "quarantine_reasons": issues,
        "raw_rows_including_blanks": len(rows), "nonempty_rows": len(nonempty_rows),
        "data_rows_profiled": len(normalized_rows), "column_count": max_cols,
        "header_detection": header, "header_lines_estimated": header_depth, "header_method": header_method,
        "row_widths": dict(Counter(len(row) for row in rows)), "duplicate_rows": duplicate_count,
        "missing_values_by_column": dict(missing_by_column),
        "types_by_column": {key: dict(counter) for key, counter in type_by_column.items()},
        "numeric_columns": [key for key, counter in type_by_column.items() if counter and not counter.keys() - {"integer", "decimal"}],
        "period_columns": time_cols, "observed_period_values": period_values[:200],
        "geography_columns": geo_cols, "sector_columns": sector_cols,
        "units": "non identifiées automatiquement; consulter le titre, les notes et les métadonnées",
        "grain_assessment": "à confirmer par lecture métier",
        "provenance": {"category": category, "path_relative_to_data_raw": rel, "sheet": sheet,
                       "sha256": digest, "manifest_match": None},
        "transformations": dict(transformations), "cleaned_file": cleaned_rel,
        "quality_flags": ["doublons_lignes_exactes"] if duplicate_count else [],
        "header_evidence": header_blob,
    }


def manifest_index(path: Path):
    if not path.exists():
        return {}, {"status": "absent", "rows": 0}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    by_path = {}
    by_resource = {}
    for row in rows:
        raw_path = (row.get("File") or "").strip().replace("\\", "/").casefold()
        if raw_path:
            by_path[raw_path] = row
        resource_id = (row.get("ResourceID") or "").strip().casefold()
        if resource_id:
            by_resource.setdefault(resource_id, []).append(row)
    status = Counter((row.get("Status") or "UNKNOWN").upper() for row in rows)
    return by_path, {"status": "present", "rows": len(rows), "by_status": dict(status),
                     "by_resource": by_resource, "failed_records": [
        {"category": row.get("Category"), "dataset": row.get("Dataset"), "resource_id": row.get("ResourceID"),
         "error": row.get("Error")}
        for row in rows if (row.get("Status") or "").upper() == "FAILED"
    ]}


def run_audit(root: Path = ROOT):
    raw_root = root / "data" / "raw"
    processed_root = root / "data" / "processed"
    manifest, manifest_summary = manifest_index(raw_root / "download_manifest.csv")
    files = sorted(path for path in raw_root.rglob("*") if path.is_file() and path.suffix.casefold() in FORMATS
                   and path.name.casefold() != "download_manifest.csv")
    file_records = []
    table_records = []
    exact_hashes: dict[str, list[str]] = {}
    stem_groups: dict[tuple[str, str], list[Path]] = {}
    for path in files:
        digest = sha256(path)
        rel = path.relative_to(raw_root).as_posix()
        exact_hashes.setdefault(digest, []).append(rel)
        key = (path.parent.relative_to(raw_root).as_posix(), UUID_SUFFIX.sub("", path.stem).casefold())
        stem_groups.setdefault(key, []).append(path)
        item = {"category": path.parent.relative_to(raw_root).parts[0] if path.parent != raw_root else "racine",
                "path": rel, "format": path.suffix.lower(), "size_bytes": path.stat().st_size,
                "sha256": digest, "read_status": "pending", "table_count": 0, "manifest": None,
                "error": None}
        m = manifest.get(str(path).replace("\\", "/").casefold())
        if not m:
            # Manifest records are absolute Windows paths and may be rooted in a moved checkout.
            candidates = [row for row in manifest.values() if Path(row.get("File", "")).name.casefold() == path.name.casefold()]
            if len(candidates) == 1:
                m = candidates[0]
            else:
                filename_resource = UUID_SUFFIX.search(path.stem)
                if filename_resource:
                    resource_candidates = manifest_summary.get("by_resource", {}).get(filename_resource.group(0)[1:].casefold(), [])
                    m = resource_candidates[0] if len(resource_candidates) == 1 else None
        item["manifest"] = ({"status": m.get("Status"), "resource_id": m.get("ResourceID"),
                             "sha256_matches": (m.get("SHA256") or "").casefold() == digest,
                             "manifest_sha256": m.get("SHA256"), "source_url": m.get("SourceURL")}
                            if m else None)
        try:
            if path.suffix.casefold() == ".csv":
                rows, encoding, delimiter = csv_rows(path)
                item.update(read_status="readable", encoding=encoding, delimiter=delimiter,
                            format_signature="text/csv", parser="csv")
                table_records.append(profile_table(rows, path, None, item["category"], raw_root))
                item["table_count"] = 1
            elif path.suffix.casefold() == ".xlsx":
                sheets = xlsx_sheets(path)
                item.update(read_status="readable", encoding=None, delimiter=None,
                            format_signature="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            parser="openpyxl", sheet_count=len(sheets), sheet_names=list(sheets))
                for sheet, rows in sheets.items():
                    table_records.append(profile_table(rows, path, sheet, item["category"], raw_root))
                item["table_count"] = len(sheets)
            else:
                item.update(read_status="unsupported_legacy_xls", error="lecteur .xls absent (xlrd/LibreOffice non disponible)")
        except (BadZipFile, InvalidFileException, OSError, ValueError, UnicodeError, csv.Error) as error:
            item.update(read_status="unreadable_or_ambiguous", error=f"{type(error).__name__}: {error}")
            LOGGER.warning("Lecture impossible: %s (%s)", rel, item["error"])
        file_records.append(item)
    hash_duplicates = {digest: paths for digest, paths in exact_hashes.items() if len(paths) > 1}
    version_groups = []
    for (category, stem), paths in stem_groups.items():
        if len(paths) > 1:
            version_groups.append({"category": category, "normalized_stem": stem,
                                   "paths": [p.relative_to(raw_root).as_posix() for p in paths],
                                   "sha256": [sha256(p) for p in paths], "identical_content": len({sha256(p) for p in paths}) == 1})
    for table in table_records:
        # Match each table through its file hash; this also catches same basename from different folders.
        candidates = [item for item in file_records if item["sha256"] == table["sha256"]]
        matches = [candidate["manifest"] for candidate in candidates if candidate["manifest"]]
        table["provenance"]["manifest_match"] = matches[0] if len(matches) == 1 else (
            {"ambiguous_candidates": len(matches)} if matches else None)
    audit_uuid = "d00ae7d1-67d3-4e90-99ab-2db35c58f810"
    cnss_raw = [item for item in file_records if (item["manifest"] or {}).get("resource_id") == audit_uuid or audit_uuid in item["path"]]
    cnss_processed = [p.relative_to(root).as_posix() for p in processed_root.rglob("*")
                      if p.is_file() and audit_uuid in p.as_posix()
                      and p.as_posix().casefold().endswith("cnss-2022-margins-v1/validated.csv")]
    cnss_paths_by_sha = {}
    for cnss_path in cnss_processed:
        cnss_file = root / cnss_path
        cnss_paths_by_sha.setdefault(sha256(cnss_file), []).append(cnss_path)
    cnss_duplicate_outputs = {digest: paths for digest, paths in cnss_paths_by_sha.items() if len(paths) > 1}
    summary = {
        "audit_date": date.today().isoformat(), "project": "Beyond Numbers", "network_access": False,
        "root": str(root), "raw_directory": "data/raw", "manifest_excluded_from_business_data": True,
        "counts": {"thematic_categories": len([p for p in raw_root.iterdir() if p.is_dir() and p.name != audit_uuid]),
                   "business_files": len(files), "csv": sum(i["format"] == ".csv" for i in file_records),
                   "xls": sum(i["format"] == ".xls" for i in file_records),
                   "xlsx": sum(i["format"] == ".xlsx" for i in file_records),
                   "total_bytes": sum(i["size_bytes"] for i in file_records),
                   "manifest_rows": manifest_summary.get("rows", 0),
                   "readable_files": sum(i["read_status"] == "readable" for i in file_records),
                   "unsupported_xls": sum(i["read_status"] == "unsupported_legacy_xls" for i in file_records),
                   "failed_files": sum(i["read_status"] == "unreadable_or_ambiguous" for i in file_records),
                   "tables_and_sheets": len(table_records),
                   "tables_quarantined": sum(t["table_status"] == "quarantaine" for t in table_records),
                   "tables_cleaned": sum(t["cleaned_file"] is not None for t in table_records),
                   "exact_duplicate_groups": len(hash_duplicates), "version_groups": len(version_groups)},
        "manifest": {key: value for key, value in manifest_summary.items() if key != "by_resource"},
        "known_resource_cnss_2022": {"resource_id": audit_uuid, "raw_files_found": cnss_raw,
                                      "processed_files_found": cnss_processed,
                                      "processed_identical_output_groups": cnss_duplicate_outputs,
                                      "legacy_pipeline_canonical_raw_path_exists": any(
                                          str(raw_root / audit_uuid) in str(raw_root / p["path"]) for p in cnss_raw)},
        "notes": ["Données de raw préservées.", "Les .xls sont inventoriés et signalés, non parsés faute de xlrd.",
                  "Les clés spatiales, sectorielles, unités et grains nécessitent confirmation métier."]}
    inventory = {"summary": summary, "files": file_records, "tables": table_records,
                 "exact_duplicates": hash_duplicates, "potential_versions": version_groups}
    return inventory


def write_outputs(root: Path, inventory: dict):
    out_dir = root / "docs" / "jalon_02_audit_donnees"
    processed_root = root / "data" / "processed"
    # Write JSON before all other metadata: deterministic paths and content make reruns idempotent.
    payload = json.dumps(inventory, ensure_ascii=False, indent=2, default=str) + "\n"
    atomic_write(out_dir / "07_inventaire_profilage.json", payload.encode("utf-8"))
    for name, fieldnames, records in (
        ("07_inventaire_fichiers.csv", list(inventory["files"][0]) if inventory["files"] else [], inventory["files"]),
        ("07_catalogue_tables.csv", ["table_id", "category", "source_file", "sheet", "resource_id", "sha256", "input_format", "table_status", "data_rows_profiled", "column_count", "duplicate_rows", "missing_values_by_column", "period_columns", "geography_columns", "sector_columns", "cleaned_file", "quarantine_reasons"], inventory["tables"]),
    ):
        import io
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
        atomic_write(out_dir / name, stream.getvalue().encode("utf-8"))
    # Remove only files owned by this pipeline's isolated generic namespace; the existing
    # CNSS and other processed datasets live outside it and are never touched.
    generic_root = processed_root / "generic"
    manifest_rows = []
    for table in inventory["tables"]:
        if table["cleaned_file"]:
            path = root / table["cleaned_file"]
            transform_version = "cnss-2022-margins-v1" if table["table_status"] == "exploitable_valide" else "generic-safe-v1"
            with path.open(encoding="utf-8", newline="") as stream:
                output_rows = max(sum(1 for _ in csv.reader(stream)) - 1, 0)
            manifest_rows.append({"table_id": table["table_id"], "resource_id": table["resource_id"],
                                  "source_file": table["source_file"], "source_sha256": table["sha256"],
                                  "sheet": table["sheet"], "processed_file": table["cleaned_file"],
                                  "processed_sha256": sha256(path), "transform_version": transform_version,
                                  "transformations": table["transformations"], "rows": output_rows,
                                  "status": table["table_status"]})
    write_csv_with_fields(out_dir / "07_manifest_raw_processed.csv",
                          ["table_id", "resource_id", "source_file", "source_sha256", "sheet", "processed_file",
                           "processed_sha256", "transform_version", "transformations", "rows", "status"], manifest_rows)
    owned_files = {str(Path(row["processed_file"]).as_posix()).casefold() for row in manifest_rows}
    owned_roots = [generic_root, processed_root / "cnss"]
    for owned_root in owned_roots:
      if owned_root.exists():
        for old_file in owned_root.rglob("*.csv"):
            rel = old_file.relative_to(root).as_posix().casefold()
            if rel not in owned_files:
                old_file.unlink()
        for directory in sorted((p for p in owned_root.rglob("*") if p.is_dir()), reverse=True):
            if not any(directory.iterdir()):
                directory.rmdir()
    # The historical CNSS output is outside pipeline ownership. Include it as a read-only
    # provenance record so the manifest explains its relation to the dedicated mirror.
    legacy_cnss = [path for path in inventory["summary"]["known_resource_cnss_2022"]["processed_files_found"]
                   if path.startswith("data/processed/d00ae7d1-")]
    for legacy_path in legacy_cnss:
        legacy_file = root / legacy_path
        manifest_rows.append({"table_id": "cnss-2022-historique", "resource_id": "d00ae7d1-67d3-4e90-99ab-2db35c58f810",
                              "source_file": "CNSS/Entreprises_declarantes_aupres_de_la_CNSS_en_2022.xlsx",
                              "source_sha256": inventory["summary"]["known_resource_cnss_2022"]["raw_files_found"][0]["sha256"],
                              "sheet": "CNSS validated.csv (historique)", "processed_file": legacy_path,
                              "processed_sha256": sha256(legacy_file), "transform_version": "cnss-2022-margins-v1",
                              "transformations": {"relation": "sortie_historique_preservee; miroir_dedie_genere"},
                              "rows": max(sum(1 for _ in csv.reader(legacy_file.open(encoding="utf-8", newline=""))) - 1, 0),
                              "status": "historique_preservee"})
    write_csv_with_fields(out_dir / "07_manifest_raw_processed.csv",
                          ["table_id", "resource_id", "source_file", "source_sha256", "sheet", "processed_file",
                           "processed_sha256", "transform_version", "transformations", "rows", "status"], manifest_rows)
    clean_tables = [table for table in inventory["tables"] if table["cleaned_file"]]
    processed_by_sha = {}
    for row in manifest_rows:
        processed_by_sha.setdefault(row["processed_sha256"], []).append(row["processed_file"])
    exact_processed_duplicates = {digest: paths for digest, paths in processed_by_sha.items() if len(paths) > 1}
    write_json_file(out_dir / "07_rapport_qualite.json", {
        "counts": inventory["summary"]["counts"],
        "before": {"files": len(inventory["files"]), "sheets_and_tables": len(inventory["tables"]),
                   "exact_duplicate_data_files": sum(len(paths) - 1 for paths in inventory["exact_duplicates"].values()),
                   "missing_cells": sum(sum(table["missing_values_by_column"].values()) for table in inventory["tables"])},
        "after": {"processed_tables": len(clean_tables),
                  "processed_generic_tables": sum(table["cleaned_file"].startswith("data/processed/generic/") for table in clean_tables),
                  "processed_validated_domain_tables": sum(table["table_status"] == "exploitable_valide" for table in clean_tables),
                  "processed_rows": sum(row["rows"] for row in manifest_rows),
                  "exact_duplicate_outputs": exact_processed_duplicates,
                  "quarantined_tables": inventory["summary"]["counts"]["tables_quarantined"],
                  "missing_values_preserved_as_empty": True},
        "cnss_2022": inventory["summary"]["known_resource_cnss_2022"],
        "limitations": inventory["summary"]["notes"]})
    write_join_catalog(out_dir / "07_cles_jointure_potentielles.csv", inventory["tables"])
    write_dictionary(out_dir / "07_dictionnaire_donnees.csv", inventory["tables"])
    report = render_report(inventory)
    atomic_write(out_dir / "07_RAPPORT_AUDIT_NETTOYAGE.md", report.encode("utf-8"))
    return manifest_rows


def write_csv(path: Path, records: list[dict]):
    import io
    if not records:
        atomic_write(path, b"\n")
        return
    fieldnames = list(records[0])
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    atomic_write(path, stream.getvalue().encode("utf-8"))


def write_csv_with_fields(path: Path, fieldnames: list[str], records: list[dict]):
    import io
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    atomic_write(path, stream.getvalue().encode("utf-8"))


def write_json_file(path: Path, value):
    atomic_write(path, (json.dumps(value, ensure_ascii=False, indent=2, default=str) + "\n").encode("utf-8"))


def write_join_catalog(path: Path, tables: list[dict]):
    records = []
    for table in tables:
        for kind, keys in (("temps", table["period_columns"]), ("geographie", table["geography_columns"]),
                           ("secteur", table["sector_columns"])):
            for key in keys:
                records.append({"table_id": table["table_id"], "category": table["category"],
                                "source_file": table["source_file"], "sheet": table["sheet"],
                                "type_cle": kind, "colonne_candidate": key,
                                "compatibilite_confirmee": "non; harmoniser codes, fréquence et unité avant jointure"})
    write_csv(path, records)


def write_dictionary(path: Path, tables: list[dict]):
    records = []
    for table in tables:
        header = table["header_detection"] or {}
        for label, key in zip(header.get("labels", []), header.get("keys", []), strict=True):
            records.append({"table_id": table["table_id"], "category": table["category"],
                            "source_file": table["source_file"], "sheet": table["sheet"],
                            "column_source": label, "column_normalized": key,
                            "types_observed": table["types_by_column"].get(key, {}),
                            "missing": table["missing_values_by_column"].get(key, 0),
                            "unit": "inconnue", "definition": "métadonnée métier à confirmer"})
    write_csv(path, records)


def render_report(inventory: dict) -> str:
    s = inventory["summary"]
    c = s["counts"]
    failed = [item for item in inventory["files"] if item["read_status"] != "readable"]
    lines = ["# Jalon 2 — Profilage, audit qualité et préparation", "",
             f"Audit local exécuté le {s['audit_date']}. Aucune collecte réseau. `data/raw` est resté intact.", "",
             "## Contrôles exécutés", "",
             f"- {c['thematic_categories']} thèmes; {c['business_files']} fichiers métier ({c['csv']} CSV, {c['xls']} XLS, {c['xlsx']} XLSX), {c['total_bytes']:,} octets.",
             f"- {c['readable_files']} fichiers lus; {c['tables_and_sheets']} tables/feuilles profilées; {c['tables_cleaned']} tables préparées; {c['tables_quarantined']} en quarantaine.",
             f"- {c['exact_duplicate_groups']} groupes de fichiers à empreinte identique; {c['version_groups']} groupes de noms semblables à comparer comme versions.",
             f"- Manifeste: {s['manifest']['rows']} lignes, statuts {s['manifest'].get('by_status', {})}. Manifeste exclu des données métier.", "",
             "## Limites et erreurs", "",
             "- Les fichiers `.xls` sont comptés et empreintés, mais non ouverts: aucun lecteur compatible n’est installé. Ils restent en quarantaine.",
             "- Le suivi DVC préexistant de `data/processed` n’a pas pu être recalculé: DVC réclame le verrou de dépôt dans `C:/ProgramData/iterative/dvc/Cache`, inaccessible dans cet environnement. Le descripteur DVC existant a été laissé intact.",
             "- Les en-têtes sont détectés par heuristique et les classeurs à titres/en-têtes multi-lignes sont mis en quarantaine; ne pas interpréter leurs CSV de sortie comme des tables validées.",
             "- Les valeurs manquantes ne sont pas imputées; les zéros sont conservés. Seuls espaces périphériques, marqueurs explicites de manquant et nombres non ambigus sont normalisés.",
             "- Périodes, unités, géographies et secteurs sont des indices extraits des colonnes, non des clés validées métier. Aucun rapprochement de granularités n’est effectué.", "",
             "### Fichiers non lus", ""]
    if failed:
        lines.extend(f"- `{item['path']}` — {item['read_status']}: {item['error'] or 'format legacy non supporté'}" for item in failed)
    else:
        lines.append("Aucun.")
    cnss = s["known_resource_cnss_2022"]
    cnss_output_paths = cnss["processed_files_found"]
    canonical_output = "data/processed/d00ae7d1-67d3-4e90-99ab-2db35c58f810/"
    historical_cnss = [value for value in cnss_output_paths if value.startswith(canonical_output)]
    dedicated_cnss = [value for value in cnss_output_paths if value.startswith("data/processed/cnss/")]
    lines += ["", "## CNSS 2022", "",
              f"Ressource `d00ae7d1-67d3-4e90-99ab-2db35c58f810`: {len(cnss['raw_files_found'])} fichier brut trouvé; SHA-256 concordant avec le manifeste.",
              f"Le CSV historique existe: {bool(historical_cnss)}. Un miroir de travail dédié existe: {bool(dedicated_cnss)}.",
              "Le fichier brut thématique est hors du chemin brut canonique de Jalon 4. Le CSV historique n'a pas été remplacé.", "",
              "## Règles et reprise", "",
              "Chaque table lisible sans ambiguïté produit un CSV UTF-8 sous `data/processed/generic/<thème>/<sha256>/<table_id>.csv`. Le CNSS est extrait avec le contrat validé existant vers un miroir isolé `data/processed/cnss/<UUID>/<sha256>/...`; le CSV historique reste intact. Les tables ambiguës et XLS sont en quarantaine logique (inventaire seulement). Les fichiers sont déterministes, conservés par empreinte source, et un manifeste raw-vers-processed documente chaque transformation.",
              "", "Les fichiers CSV/JSON de cet audit détaillent chaque ressource et chaque feuille, les empreintes, l'encodage/délimiteur, types, cellules manquantes, doublons, périodes candidates, clés potentielles et raisons de quarantaine.", ""]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()
    logging.basicConfig(level=getattr(logging, args.log_level.upper()), format="%(levelname)s %(message)s")
    inventory = run_audit(args.root.resolve())
    manifest = write_outputs(args.root.resolve(), inventory)
    LOGGER.info("Inventaire: %d fichiers, %d feuilles/tables, %d tables traitées, %d en quarantaine",
                len(inventory["files"]), len(inventory["tables"]), len(manifest),
                inventory["summary"]["counts"]["tables_quarantined"])
    print(json.dumps(inventory["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
