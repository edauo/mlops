"""Shared, source-aware helpers for the Construction data parsers."""

from __future__ import annotations

import csv
import hashlib
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data/raw/Construction"
MANIFEST = ROOT / "data/raw/download_manifest.csv"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def text(value: object) -> str:
    return " ".join(str(value or "").replace("\xa0", " ").split()).strip()


def key(value: object) -> str:
    normalized = unicodedata.normalize("NFKD", text(value)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", normalized.casefold()).strip()


def number(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    raw = text(value).replace("\u202f", "").replace(" ", "")
    if raw.casefold() in {"", "-", "–", "—", "...", "…", "na", "n/a", "non disponible", "nd"}:
        return None
    # Source CSVs are semicolon delimited and use decimal dots; tolerate decimal commas
    # only when no dot is present, without guessing thousands separators.
    if "," in raw and "." not in raw:
        raw = raw.replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def source_catalog() -> dict[str, dict[str, str]]:
    with MANIFEST.open(encoding="utf-8-sig", newline="") as stream:
        records = csv.DictReader(stream)
        return {row["ResourceID"].lower(): row for row in records
                if row["Category"] == "Construction" and row["Status"] == "OK"}


def source_for(path: Path, catalog: dict[str, dict[str, str]]) -> dict[str, str]:
    match = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})", path.name, re.I)
    if not match:
        raise ValueError(f"UUID de ressource absent du nom de fichier: {path.name}")
    resource_id = match.group(1).lower()
    meta = catalog.get(resource_id)
    if not meta:
        raise ValueError(f"Ressource absente du manifeste officiel OK: {resource_id}")
    if not meta["SourceURL"].startswith("https://data.gov.ma/"):
        raise ValueError(f"Source hors data.gov.ma: {meta['SourceURL']}")
    digest = sha256(path)
    if digest.lower() != meta["SHA256"].lower():
        raise ValueError(f"SHA-256 différent du manifeste pour {resource_id}")
    return {
        "resource_id": resource_id,
        "dataset_id": meta["DatasetID"],
        "source_url": meta["SourceURL"],
        "source_file": path.relative_to(ROOT).as_posix(),
        "sha256": digest,
        "source_title": meta["Dataset"],
    }


REGIONS = {
    "beni mellal khenifra": "Béni Mellal-Khénifra",
    "casablanca settat": "Casablanca-Settat",
    "draa tafilalet": "Drâa-Tafilalet",
    "fes meknes": "Fès-Meknès",
    "guelmim oued noun": "Guelmim-Oued Noun",
    "laayoune sakia el hamra": "Laâyoune-Sakia El Hamra",
    "marrakech safi": "Marrakech-Safi",
    "oriental": "Oriental",
    "rabat sale kenitra": "Rabat-Salé-Kénitra",
    "souss massa": "Souss-Massa",
    "tanger tetouan al hoceima": "Tanger-Tétouan-Al Hoceïma",
    "dakhla oued ed dahab": "Dakhla-Oued Ed-Dahab",
}


def normalize_region(value: object) -> str:
    normalized = key(text(value).replace("�", "e"))
    normalized = {
        "laeyoune sakia el hamra": "laayoune sakia el hamra",
        "drea tafilalet": "draa tafilalet",
        "tanger tetouan al hoceima": "tanger tetouan al hoceima",
    }.get(normalized, normalized)
    if normalized in REGIONS:
        return REGIONS[normalized]
    return text(value)
