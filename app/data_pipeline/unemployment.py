"""Preparation and quality gate for the HCP unemployment workbook.

The source workbook is never rewritten. The normalized output is a review
candidate; it is not an ingestion-ready dataset until provenance and flagged
values have been reviewed.
"""

import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path
import unicodedata
from urllib.parse import urlsplit

from openpyxl import load_workbook

from app.data_pipeline.source import atomic_write, official_url, write_json


VERSION = "hcp-unemployment-long-v1"
CATALOG_URL = "https://www.data.gov.ma/data/fr/dataset/data_i3287"
DATASET_ID = "e8c95426-bde8-4ae0-95a0-b13ecf2ff4b6"
RESOURCE_ID = "24fcc252-a294-484a-87ca-a08b2ab10405"
FIELDNAMES = (
    "year", "milieu", "region", "sex", "rate_percent", "status", "source_cell", "issue"
)
EXPECTED_MILIEUX = {"National", "Urbain", "Rural"}
EXPECTED_SEXES = {"Total", "Masculin", "Féminin"}
EXPECTED_REGIONS = {
    "Béni Mellal-Khénifra", "Casablanca-settat", "Drâa-Tafilalet", "Ensemble",
    "Fès-Meknès", "Marrakech-safi", "Oriental", "Rabat-Salé-Kénitra",
    "Régions du Sud", "Souss-Massa", "Tanger-Tétouan-Al Hoceïma",
}
MISSING_MARKERS = {"", "-", "–", "—"}


def _csv_bytes(rows: list[dict]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=FIELDNAMES)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def _source_digest(path: Path) -> tuple[str, int]:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            size += len(chunk)
            digest.update(chunk)
    return digest.hexdigest(), size


def prepare_workbook(path: Path) -> tuple[list[dict], list[dict], dict]:
    """Read the wide HCP workbook and return a lossless, long-form candidate."""
    path = path.resolve(strict=True)
    digest, size = _source_digest(path)
    workbook = load_workbook(path, data_only=True, read_only=True, keep_links=False)
    rows: list[dict] = []
    checks: list[dict] = []

    def report(rule: str, status: str, detail: str) -> None:
        checks.append({"rule": rule, "status": status, "detail": detail})

    try:
        if len(workbook.worksheets) != 1:
            raise ValueError("Le classeur HCP doit contenir exactement un onglet")
        sheet = workbook.worksheets[0]
        if sheet.max_row > 500 or sheet.max_column > 30 or sheet.max_row < 3 or sheet.max_column < 4:
            raise ValueError("Dimensions du classeur HCP inattendues")

        header = next(sheet.iter_rows(min_row=2, max_row=2, values_only=True))
        expected_headers = ("milieu", "region", "sexe")
        actual_headers = tuple(_normalize(str(value or "")) for value in header[:3])
        if actual_headers != expected_headers:
            raise ValueError(f"En-têtes inattendus: {actual_headers}")
        years = []
        for value in header[3:sheet.max_column]:
            try:
                year = int(value)
            except (TypeError, ValueError):
                raise ValueError("Les colonnes après Milieu/Région/Sexe doivent être des années") from None
            if not 1900 <= year <= 2100 or year in years:
                raise ValueError("Année invalide ou dupliquée dans l'en-tête")
            years.append(year)
        if not years:
            raise ValueError("Aucune année trouvée")

        seen: set[tuple] = set()
        milieus: set[str] = set()
        regions: set[str] = set()
        sexes: set[str] = set()
        pending: list[tuple[dict, object]] = []
        for excel_row, values in enumerate(
            sheet.iter_rows(min_row=3, max_col=3 + len(years), values_only=True), start=3
        ):
            milieu, region, sex = (str(value).strip() if value is not None else "" for value in values[:3])
            if not any((milieu, region, sex, *values[3:])):
                continue
            if not (milieu and region and sex):
                raise ValueError(f"Dimension vide à la ligne Excel {excel_row}")
            key = (milieu, region, sex)
            if key in seen:
                raise ValueError(f"Combinaison milieu/région/sexe dupliquée à la ligne {excel_row}")
            seen.add(key)
            milieus.add(milieu)
            regions.add(region)
            sexes.add(sex)
            for column, (year, value) in enumerate(zip(years, values[3:], strict=True), start=4):
                locator = f"'{sheet.title}'!{_excel_column(column)}{excel_row}"
                pending.append(({
                    "year": year, "milieu": milieu, "region": region, "sex": sex,
                    "rate_percent": None, "status": "missing", "source_cell": locator, "issue": "",
                }, value))

        if milieus != EXPECTED_MILIEUX or regions != EXPECTED_REGIONS or sexes != EXPECTED_SEXES:
            report("dimension.categories", "FAIL",
                   f"Milieux={sorted(milieus)}; régions={sorted(regions)}; sexes={sorted(sexes)}")
        else:
            report("dimension.categories", "PASS", "Milieux, régions et sexes attendus reconnus")

        invalid_values = 0
        for row, value in pending:
            if value is None or (isinstance(value, str) and value.strip() in MISSING_MARKERS):
                row["issue"] = "source_missing_marker"
            elif isinstance(value, (int, float)) and not isinstance(value, bool):
                numeric = float(value)
                if not 0 <= numeric <= 100:
                    invalid_values += 1
                    report("values.range", "FAIL", f"Taux hors de [0, 100] à {row['source_cell']}")
                    continue
                row["rate_percent"] = numeric
                row["status"] = "observed"
                if numeric == 0:
                    row["status"] = "review_required"
                    row["issue"] = "zero_requires_source_definition"
            else:
                invalid_values += 1
                report("values.type", "FAIL", f"Valeur non numérique inattendue à {row['source_cell']}")
                continue
            rows.append(row)

        if not invalid_values:
            report("values.range_and_type", "PASS", "Toutes les valeurs sont numériques ou reconnues comme manquantes et dans [0, 100]")
        count = Counter(row["status"] for row in rows)
        report("structure.unique_keys", "PASS", f"{len(seen)} lignes de dimensions uniques")
        report("structure.coverage", "PASS" if len(seen) == 99 else "FAIL",
               f"{len(seen)} combinaisons; 99 attendues")
        expected_cells = len(seen) * len(years)
        report("structure.cell_count", "PASS" if len(rows) == expected_cells else "FAIL",
               f"{len(rows)} cellules converties; {expected_cells} attendues")
        report("missing.preserved", "WARNING" if count["missing"] else "PASS",
               f"{count['missing']} cellules manquantes conservées comme nulles, jamais remplacées par zéro")
        report("zero.review", "REVIEW" if count["review_required"] else "PASS",
               f"{count['review_required']} zéros conservés et mis en revue; aucune correction automatique")
    finally:
        workbook.close()

    source = {
        "input_file_name": path.name,
        "input_sha256": digest,
        "input_size_bytes": size,
        "dataset_id": DATASET_ID,
        "resource_id": RESOURCE_ID,
        "producer": "HCP",
        "license": "ODbL",
        "catalog_url": CATALOG_URL,
        "catalog_host_allowed": urlsplit(official_url(CATALOG_URL)).hostname in {"data.gov.ma", "www.data.gov.ma"},
        "binary_provenance_verified": False,
        "provenance_note": "Fichier local fourni; son empreinte n'a pas été comparée à un téléchargement officiel.",
    }
    report("source.catalog_host", "PASS", "Fiche de catalogue sur data.gov.ma")
    report("source.binary_provenance", "REVIEW", source["provenance_note"])
    return rows, checks, source


def _excel_column(number: int) -> str:
    result = ""
    while number:
        number, remainder = divmod(number - 1, 26)
        result = chr(65 + remainder) + result
    return result


def _normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value.strip().casefold())
    return "".join(char for char in normalized if not unicodedata.combining(char))


def run_preparation(input_path: Path, output_dir: Path) -> dict:
    rows, checks, source = prepare_workbook(input_path)
    blocker_statuses = {"FAIL", "REVIEW"}
    ready = not any(check["status"] in blocker_statuses for check in checks)
    counts = Counter(row["status"] for row in rows)
    output_dir.mkdir(parents=True, exist_ok=True)
    candidate_path = output_dir / "candidate_long.csv"
    atomic_write(candidate_path, _csv_bytes(rows))
    report = {
        "transform_version": VERSION,
        "created_at": datetime.now(UTC).isoformat(),
        "status": "READY" if ready else "REVIEW_REQUIRED",
        "ingestion_ready": ready,
        "source": source,
        "rows": len({(r["milieu"], r["region"], r["sex"]) for r in rows}),
        "year_count": len({r["year"] for r in rows}),
        "cell_count": len(rows),
        "values_by_status": dict(counts),
        "checks": checks,
        "candidate_output": candidate_path.name,
        "validated_output": None if not ready else "validated.csv",
        "cleaning_policy": {
            "missing_markers": ["-", "–", "—", "cellule vide"],
            "imputation": "none",
            "zero_values": "preserved and routed to review; never converted automatically",
            "source_file": "read-only",
        },
    }
    write_json(output_dir / "quality_report.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Préparer et contrôler le classeur HCP chômage")
    parser.add_argument("--input", required=True, type=Path, help="Classeur local; conservé intact")
    parser.add_argument("--output-dir", type=Path, default=Path("data/interim/hcp_unemployment"))
    args = parser.parse_args()
    report = run_preparation(args.input, args.output_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
