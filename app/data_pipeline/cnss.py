import csv
import io
import re
import unicodedata
from pathlib import Path
from zipfile import ZipFile

from openpyxl import load_workbook


VERSION = "cnss-2022-margins-v1"
INDICATOR = "cnss_declarants"
BLOCKS = {"par region administrative": ("region", 12), "par secteur d'activite": ("sector", 10)}
REGIONS = (
    "Marrakech-Safi", "Rabat-Salé-Kénitra", "Souss-Massa", "Béni Mellal-Khénifra",
    "Drâa-Tafilalet", "Eddakhla-Oued Eddahab", "Fès-Meknès", "Grand Casablanca-Settat",
    "Guelmim-Oued Noun", "Laayoune-Sakia El Hamra", "Oriental", "Tanger-Tetouan-Al Hoceima",
)
SECTORS = (
    "Commerce", "Services", "Construction", "Agriculture, sylviculture et pêche",
    "Hébergement et restauration", "Industrie manufacturière", "Transports et entreposage",
    "Information et communication", "Activités financières et d'assurance", "Autres",
)


def normalized(value) -> str:
    value = str(value or "").replace("’", "'").casefold()
    value = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    return " ".join(value.split())


def code(label: str) -> str:
    return "cnss-" + re.sub(r"[^a-z0-9]+", "-", normalized(label)).strip("-")


def extract(path: Path) -> list[dict]:
    with ZipFile(path) as archive:
        if "xl/workbook.xml" not in archive.namelist():
            raise ValueError("Le fichier ZIP ne contient pas de classeur XLSX")
        if sum(entry.file_size for entry in archive.infolist()) > 20 * 1024 * 1024:
            raise ValueError("Classeur décompressé trop volumineux")
    workbook = load_workbook(path, data_only=True, read_only=True, keep_links=False)
    try:
        if len(workbook.worksheets) != 1:
            raise ValueError("Le classeur CNSS doit contenir un onglet")
        sheet = workbook.worksheets[0]
        if sheet.max_row > 500 or sheet.max_column > 30:
            raise ValueError("Dimensions du classeur inattendues")
        rows = []
        found = set()
        dimension = None
        header = False
        for line, (label, count, share) in enumerate(sheet.iter_rows(max_col=3, values_only=True), 1):
            key = normalized(label)
            if key in BLOCKS:
                if dimension or key in found:
                    raise ValueError("Bloc CNSS incomplet ou répété")
                found.add(key)
                dimension = BLOCKS[key][0]
                header = False
            elif dimension and not header:
                if normalized(count) == "nombre des entreprises declarantes 2022" and normalized(share) == "en%":
                    header = True
            elif dimension and (key or count is not None or share is not None):
                rows.append({
                    "dimension": dimension, "label": label, "value": count, "share": share,
                    "locator": f"'{sheet.title}'!B{line}", "total": key == "total",
                })
                if key == "total":
                    dimension = None
        if dimension or found != BLOCKS.keys():
            raise ValueError("Les ventilations CNSS attendues sont absentes ou incomplètes")
        return rows
    finally:
        workbook.close()


def csv_bytes(rows: list[dict]) -> bytes:
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8")


def validate(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    observations, checks = [], []

    def report(rule: str, passed: bool, detail: str, failure: str = "FAIL"):
        checks.append({"rule": rule, "status": "PASS" if passed else failure, "detail": detail})

    report("structure", True, "Classeur XLSX, deux blocs et en-têtes 2022 reconnus")
    totals = []
    for dimension, reference in (("region", REGIONS), ("sector", SECTORS)):
        entries = [r for r in rows if r["dimension"] == dimension and not r["total"]]
        total = next(r["value"] for r in rows if r["dimension"] == dimension and r["total"])
        totals.append(total)
        labels = {code(label): label for label in reference}
        codes = [code(row["label"]) for row in entries]
        report(f"{dimension}.coverage", len(codes) == len(labels) and set(codes) == labels.keys(),
               f"{len(codes)} catégories, {len(set(codes))} clés distinctes, {len(labels)} attendues")
        count_values = [r["value"] for r in entries]
        valid = all(value is None or type(value) is int and value >= 0 for value in count_values)
        missing = count_values.count(None)
        report(f"{dimension}.values", valid, "Effectifs entiers positifs ou nuls, ou absents")
        report(f"{dimension}.missing", missing == 0, f"{missing} cellule(s) vide(s)", "WARNING")
        subtotal = sum(value for value in count_values if type(value) is int)
        coherent = type(total) is int and total > 0 and (subtotal <= total if missing else subtotal == total)
        report(f"{dimension}.total", coherent, f"Somme des détails {subtotal}, total publié {total}")
        shares_ok = coherent and all(
            row["value"] is None or (
                type(row["value"]) is int and type(row["share"]) in (int, float)
                and abs(row["share"] - row["value"] / total) < 0.000001
            ) for row in entries
        )
        report(f"{dimension}.shares", shares_ok, "Parts comparées à effectif / total", "WARNING")
        if valid:
            for row, key in zip(entries, codes, strict=True):
                if key in labels:
                    observations.append({
                        "dimension": dimension, "code": key, "label": labels[key],
                        "source_label": row["label"], "period": "2022-01-01",
                        "indicator": INDICATOR, "unit": "entreprise déclarante",
                        "value": row["value"], "status": "missing" if row["value"] is None else "observed",
                        "locator": row["locator"],
                    })
    report("same_population", totals[0] == totals[1], "Les deux marges doivent avoir le même total")
    return observations, checks
