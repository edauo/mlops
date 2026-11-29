import csv
import hashlib
import json
import os
import tempfile
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import UUID


ROOT = Path(__file__).resolve().parents[2]
RESOURCE = UUID("d00ae7d1-67d3-4e90-99ab-2db35c58f810")
MAX_BYTES = 5 * 1024 * 1024


def official_url(url: str) -> str:
    info = urlsplit(url)
    if info.scheme != "https" or info.netloc not in {"data.gov.ma", "www.data.gov.ma"}:
        raise ValueError("URL hors de data.gov.ma")
    return url


@dataclass(frozen=True)
class Source:
    id: UUID
    dataset: UUID
    catalog: str
    download: str
    producer: str
    license: str


@dataclass(frozen=True)
class RawFile:
    sha256: str
    size: int
    retrieved_at: str
    url: str
    etag: str | None = None
    modified: str | None = None


def get_source() -> Source:
    index = ROOT / "docs/jalon_02_audit_donnees/01_INVENTAIRE_SOURCES.csv"
    with index.open(encoding="utf-8") as stream:
        row = next(row for row in csv.DictReader(stream) if row["id_audit"] == "DATA-01")
    if UUID(row["ressource_id"]) != RESOURCE or str(RESOURCE) not in row["telechargement_url"]:
        raise ValueError("Ressource hors du périmètre CNSS 2022")
    return Source(
        RESOURCE, UUID(row["jeu_id"]), official_url(row["fiche_url"]),
        official_url(row["telechargement_url"]), row["producteur"], row["licence_affichee"],
    )


class OfficialRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        official_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        stream.write(data)
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def write_json(path: Path, value) -> None:
    data = json.dumps(value, ensure_ascii=False, indent=2, default=str)
    atomic_write(path, (data + "\n").encode("utf-8"))


def raw_path(root: Path, source: Source, digest: str) -> Path:
    return root / "raw" / str(source.id) / digest / "source.xlsx"


def ingest(source: Source, root: Path, offline: bool = False) -> tuple[RawFile, Path, str]:
    index = root / "pipeline-cache" / f"{source.id}.json"
    cached = RawFile(**json.loads(index.read_text(encoding="utf-8"))) if index.exists() else None
    if offline and cached is None:
        manifests = sorted((root / "raw" / str(source.id)).glob("*/source.json"))
        if not manifests:
            raise FileNotFoundError("Aucune acquisition officielle en cache")
        if len(manifests) != 1:
            raise ValueError("Plusieurs versions restaurées. Sélectionner une version avec DVC.")
        metadata = json.loads(manifests[0].read_text(encoding="utf-8"))
        if metadata.get("source") != str(source.id) or metadata.get("catalog") != source.catalog:
            raise ValueError("Manifeste brut associé à une autre source")
        cached = RawFile(**{field.name: metadata[field.name] for field in fields(RawFile)})
    if cached:
        official_url(cached.url)
        if len(cached.sha256) != 64 or any(c not in "0123456789abcdef" for c in cached.sha256):
            raise ValueError("Empreinte de cache invalide")
        path = raw_path(root, source, cached.sha256)
        content = path.read_bytes()
        if len(content) != cached.size or hashlib.sha256(content).hexdigest() != cached.sha256:
            raise ValueError("Le cache brut a été altéré")
        if offline:
            return cached, path, "offline-cache"

    headers = {"User-Agent": "BeyondNumbers/0.1"}
    if cached and cached.etag:
        headers["If-None-Match"] = cached.etag
    if cached and cached.modified:
        headers["If-Modified-Since"] = cached.modified
    request = Request(official_url(source.download), headers=headers)
    try:
        with build_opener(OfficialRedirect()).open(request, timeout=15) as response:
            url = official_url(response.url)
            content = response.read(MAX_BYTES + 1)
            etag = response.headers.get("ETag")
            modified = response.headers.get("Last-Modified")
    except HTTPError as error:
        if error.code == 304 and cached:
            return cached, path, "not-modified"
        raise
    if not content.startswith(b"PK\x03\x04") or len(content) > MAX_BYTES:
        raise ValueError("La réponse ne correspond pas au classeur attendu")
    digest = hashlib.sha256(content).hexdigest()
    path = raw_path(root, source, digest)
    if path.exists() and path.read_bytes() != content:
        raise ValueError("Conflit avec la copie brute existante")
    mode = "existing-bytes" if path.exists() else "downloaded"
    if not path.exists():
        atomic_write(path, content)
    retrieved_at = cached.retrieved_at if cached and cached.sha256 == digest else datetime.now(UTC).isoformat()
    current = RawFile(digest, len(content), retrieved_at, url, etag, modified)
    write_json(index, asdict(current))
    return current, path, mode
