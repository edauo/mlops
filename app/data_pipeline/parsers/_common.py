"""Shared, provenance-preserving helpers for environment-domain parsers."""

from __future__ import annotations

import csv
import hashlib
import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

ROOT = Path(__file__).resolve().parents[3]
FIELDS = (
    "domain", "indicator_code", "indicator", "value", "value_raw", "unit",
    "measure_type", "aggregation", "frequency", "period", "dimensions_json",
    "status", "issue", "resource_id", "dataset_id", "source_url", "source_file",
    "source_sheet", "source_sha256", "source_row", "source_column", "source_cell",
)
UUID_RE = re.compile(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})$", re.I)


def manifest(root: Path) -> dict[str, dict]:
    path = root / "data/raw/download_manifest.csv"
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return {row["ResourceID"].lower(): row for row in csv.DictReader(stream)}


def resource_id(path: Path) -> str:
    match = UUID_RE.search(path.stem)
    if not match:
        raise ValueError(f"ResourceID absent du nom de fichier : {path.name}")
    return match.group(1).lower()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def sheets(path: Path):
    """Yield (sheet name, rows) for .xlsx or legacy .xls without altering Raw."""
    if path.suffix.casefold() == ".xlsx":
        book = openpyxl.load_workbook(path, read_only=True, data_only=True, keep_links=False)
        try:
            for sheet in book.worksheets:
                yield sheet.title, [list(row) for row in sheet.iter_rows(values_only=True)]
        finally:
            book.close()
    elif path.suffix.casefold() == ".xls":
        try:
            import xlrd
        except ImportError as exc:
            raise RuntimeError("xlrd>=2.0.2 requis pour lire les ressources .xls") from exc
        book = xlrd.open_workbook(path, on_demand=True)
        try:
            for sheet in book.sheets():
                yield sheet.name, [[cell.value for cell in row] for row in sheet.get_rows()]
        finally:
            book.release_resources()
    else:
        raise ValueError(f"Format non pris en charge : {path.suffix}")


def cell_ref(col: int, row: int) -> str:
    result = ""
    while col:
        col, rem = divmod(col - 1, 26)
        result = chr(65 + rem) + result
    return f"{result}{row}"


def text(value) -> str:
    return str(value).strip() if value is not None else ""


def numeric(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    raw = text(value).replace("\u00a0", " ").replace("\u202f", " ").strip()
    if raw.casefold() in {"", "nd", "n.d.", "n/a", "-", "#ref!"}:
        return None
    compact = raw.replace(" ", "")
    if re.fullmatch(r"[+-]?\d+(?:[,.]\d+)?", compact):
        return float(compact.replace(",", "."))
    return None


def year(value):
    if isinstance(value, (date, datetime)):
        return str(value.year)
    if isinstance(value, (int, float)) and not isinstance(value, bool) and float(value).is_integer():
        value = int(value)
    raw = text(value)
    return raw if re.fullmatch(r"(?:19|20|21)\d{2}", raw) else None


def source_meta(path: Path, rid: str, sources: dict[str, dict]):
    meta = sources.get(rid)
    if not meta or meta.get("Status") != "OK":
        raise ValueError(f"Ressource absente ou non OK dans download_manifest.csv: {rid}")
    url = meta.get("SourceURL", "")
    parsed = urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {"data.gov.ma", "www.data.gov.ma"}:
        raise ValueError(f"URL source hors data.gov.ma: {url}")
    digest = sha256(path)
    if digest.casefold() != meta["SHA256"].casefold():
        raise ValueError(f"SHA-256 Raw divergent du manifeste : {path.name}")
    return {
        "resource_id": rid, "dataset_id": meta["DatasetID"], "source_url": url,
        "source_file": path.relative_to(ROOT).as_posix(), "source_sha256": digest,
    }


def observation(domain: str, meta: dict, sheet: str, row_no: int, col_no: int,
                indicator: str, value, unit: str, frequency: str, period: str,
                dimensions: dict | None = None, measure: str = "measure",
                aggregation: str = "non_additive", issue: str = "") -> dict:
    cell = cell_ref(col_no, row_no)
    return {
        "domain": domain, "indicator_code": re.sub(r"[^a-z0-9]+", "_", indicator.casefold()).strip("_"),
        "indicator": indicator, "value": value, "value_raw": str(value), "unit": unit,
        "measure_type": measure, "aggregation": aggregation, "frequency": frequency,
        "period": period, "dimensions_json": json.dumps(dimensions or {}, ensure_ascii=False, sort_keys=True),
        "status": "CANDIDATE" if not issue else "REVIEW", "issue": issue,
        **meta, "source_sheet": sheet, "source_row": row_no, "source_column": col_no,
        "source_cell": f"'{sheet}'!{cell}",
    }


def write_csv(path: Path, rows: list[dict], fields=FIELDS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def run(root: Path, domain: str, parser):
    """Inventory every source file, run a specialist parser, and write auditable outputs."""
    root = root.resolve(strict=True)
    if root != ROOT.resolve(strict=True):
        raise ValueError(f"Worktree isolé: parsage autorisé uniquement dans {ROOT}")
    sources = manifest(root)
    directory = root / "data/raw" / domain
    files = sorted(p for p in directory.iterdir() if p.is_file())
    inventory, output, exclusions = [], [], []
    for path in files:
        rid = resource_id(path)
        meta = source_meta(path, rid, sources)
        table_info = []
        try:
            sheets_found = list(sheets(path))
            for sheet_name, matrix in sheets_found:
                table_info.append({"sheet": sheet_name, "rows": len(matrix),
                                   "columns": max((len(r) for r in matrix), default=0)})
            records, reason = parser(path, meta, sheets_found)
            output.extend(records)
            status = "CANDIDATE" if records and all(r["status"] == "CANDIDATE" for r in records) else "REVIEW" if records else "EXCLUDED"
            if status == "REVIEW" and not reason:
                reason = "; ".join(sorted({r["issue"] for r in records if r["issue"]}))
            if not records:
                exclusions.append({"resource_id": rid, "file": meta["source_file"], "reason": reason})
        except Exception as exc:
            status, reason = "REVIEW", f"Lecture ou validation impossible: {type(exc).__name__}: {exc}"
            exclusions.append({"resource_id": rid, "file": meta["source_file"], "reason": reason})
        inventory.append({**meta, "file_name": path.name, "bytes": path.stat().st_size,
                          "format": path.suffix.lower(), "status": status,
                          "tables": table_info, "reason": reason if status != "CANDIDATE" else ""})
    out = root / "data/processed/environment" / domain
    silver = out / "silver.csv"
    candidates = out / "gold_candidates.csv"
    write_csv(silver, output)
    gold_rows = [row for row in output if row["status"] == "CANDIDATE"]
    write_csv(candidates, gold_rows)
    report = {
        "domain": domain, "raw_file_count": len(files), "silver_observation_count": len(output),
        "gold_candidate_count": len(gold_rows), "review_count": sum(r["status"] == "REVIEW" for r in output),
        "periods": sorted({r["period"] for r in output}),
        "units": sorted({r["unit"] for r in output}),
        "duplicate_source_cells": len(output) - len({(r["resource_id"], r["source_sheet"], r["source_cell"]) for r in output}),
        "duplicate_grains": len(output) - len({(r["resource_id"], r["indicator_code"], r["frequency"], r["period"], r["dimensions_json"]) for r in output}),
        "inventory": inventory, "exclusions": exclusions,
        "silver_path": silver.relative_to(root).as_posix(),
        "gold_candidates_path": candidates.relative_to(root).as_posix(),
    }
    (out / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [f"# {domain} — rapport de traitement", "", "Toutes les ressources viennent du manifeste local; les URL sont vérifiées sur data.gov.ma et l'empreinte SHA-256 est comparée avant lecture.", "",
             f"- Fichiers Raw inventoriés : {len(files)}", f"- Observations Silver : {len(output)}",
             f"- Candidats Gold : {len(gold_rows)}", f"- Observations en revue : {report['review_count']}",
             f"- Périodes présentes : {', '.join(report['periods']) if report['periods'] else 'aucune'}",
             f"- Unités : {', '.join(report['units']) if report['units'] else 'aucune'}",
             f"- Cellules source dupliquées : {report['duplicate_source_cells']}", "",
             f"- Grains dupliqués dans une ressource : {report['duplicate_grains']}", "",
             "## Ressources et exclusions", "", "| Ressource | État | Feuilles (lignes × colonnes) | Motif |", "|---|---|---|---|"]
    for item in inventory:
        dims = ", ".join(f"{t['sheet']} ({t['rows']}×{t['columns']})" for t in item["tables"])
        lines.append(f"| `{item['resource_id']}` | {item['status']} | {dims or '—'} | {item.get('reason','')} |")
    (out / "report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report
