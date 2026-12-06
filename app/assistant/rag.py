"""Data.gov.ma-only corpus preparation and local TF-IDF retrieval index."""

import argparse
import csv
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CORPUS = ROOT / "data" / "rag" / "corpus.jsonl"
DEFAULT_INDEX = ROOT / "outputs" / "rag" / "index.joblib"
ALLOWED_HOSTS = {"data.gov.ma", "www.data.gov.ma"}


def _chunks(text: str, size: int = 500, overlap: int = 60) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    result = []
    start = 0
    while start < len(cleaned):
        end = min(len(cleaned), start + size)
        if end < len(cleaned):
            boundary = cleaned.rfind(" ", start, end)
            if boundary > start + size // 2:
                end = boundary
        result.append(cleaned[start:end].strip())
        if end == len(cleaned):
            break
        start = max(start + 1, end - overlap)
    return result


def _record_id(source: str, locator: str, text: str, version: str) -> str:
    raw = "|".join((source, locator, text, version)).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def build_corpus(source_csv: Path, output_jsonl: Path) -> list[dict]:
    with source_csv.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError("Le snapshot officiel est vide.")

    chunks: list[dict] = []
    seen_definitions = set()
    for row in rows:
        for field in ("catalog_url", "resource_url"):
            parsed = urlparse(row.get(field, ""))
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                raise ValueError(f"Source RAG interdite dans {field}.")
        if row.get("status") != "observed" or not row.get("value"):
            continue

        source = row["resource_url"]
        base = {
            "source_id": row["source_resource_id"],
            "dataset_id": row["dataset_id"],
            "dataset_version_id": row["dataset_version_id"],
            "sha256": row["sha256"],
            "transform_version": row["transform_version"],
            "catalog_url": row["catalog_url"],
            "resource_url": source,
            "producer": row["producer"],
            "license": row["license"],
            "indicator": row["indicator_code"],
            "indicator_label": row.get("indicator_label") or row["indicator_code"],
            "period": str(row["starts_on"])[:4] if row.get("grain") == "year" else str(row["starts_on"]),
            "unit": row["unit"],
        }

        definition = (row.get("indicator_definition") or "").strip()
        definition_key = (row["indicator_code"], row["source_resource_id"], row["dataset_version_id"])
        if definition and definition_key not in seen_definitions:
            seen_definitions.add(definition_key)
            definition_text = f"{base['indicator_label']}. Définition officielle publiée par {base['producer']}: {definition}"
            for index, text in enumerate(_chunks(definition_text)):
                chunks.append({**base, "chunk_id": _record_id(source, "definition", text, str(base["dataset_version_id"])),
                               "source_locator": "Définition de l'indicateur", "kind": "indicator_definition",
                               "chunk_index": index, "text": text})

        if row.get("region_code"):
            dimension, entity, code = "région", row["region_label"], row["region_code"]
        elif row.get("sector_code"):
            dimension, entity, code = "secteur", row["sector_label"], row["sector_code"]
        else:
            continue
        text_value = (
            f"{base['producer']} publie {row['value']} {row['unit']} pour {entity} ({dimension}) "
            f"en {str(row['starts_on'])[:4]}. Indicateur: {base['indicator_label']}. "
            f"Définition: {definition or 'Effectif publié dans le tableau source.'}"
        )
        for index, text in enumerate(_chunks(text_value)):
            chunks.append({
                **base, "chunk_id": _record_id(source, row["source_locator"], text, str(base["dataset_version_id"])),
                "source_locator": row["source_locator"], "kind": "official_observation",
                "dimension": dimension, "entity": entity, "entity_code": code, "value": row["value"],
                "chunk_index": index, "text": text,
            })

    if not chunks:
        raise ValueError("Aucun passage officiel exploitable n'a été préparé.")
    output_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with output_jsonl.open("w", encoding="utf-8", newline="\n") as stream:
        for item in chunks:
            stream.write(json.dumps(item, ensure_ascii=False, sort_keys=True) + "\n")
    return chunks


def build_index(corpus_jsonl: Path, output_index: Path) -> int:
    chunks = [json.loads(line) for line in corpus_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    if not chunks:
        raise ValueError("Le corpus RAG ne contient aucun passage.")
    for chunk in chunks:
        parsed = urlparse(chunk["resource_url"])
        catalog = urlparse(chunk["catalog_url"])
        if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
            raise ValueError("Le corpus contient une source hors data.gov.ma.")
        if catalog.scheme != "https" or catalog.hostname not in ALLOWED_HOSTS:
            raise ValueError("Le corpus contient une source hors data.gov.ma.")
    vectorizer = TfidfVectorizer(
        strip_accents="unicode", lowercase=True, ngram_range=(1, 2),
        token_pattern=r"(?u)\b\w\w+\b", sublinear_tf=True,
    )
    matrix = vectorizer.fit_transform([chunk["text"] for chunk in chunks])
    output_index.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"vectorizer": vectorizer, "matrix": matrix, "chunks": chunks,
                 "retrieval": "tfidf_word_unigram_bigram_v1"}, output_index, compress=3)
    _load_index.cache_clear()
    return len(chunks)


@lru_cache(maxsize=2)
def _load_index(index_path: str):
    path = Path(index_path)
    if not path.is_file():
        raise FileNotFoundError("L'index RAG n'a pas encore été construit.")
    return joblib.load(path)


def retrieve(query: str, index_path: Path = DEFAULT_INDEX, top_k: int = 5, min_score: float = 0.08,
             allowed_kinds: set[str] | None = None) -> list[dict]:
    index = _load_index(str(index_path))
    vector = index["vectorizer"].transform([query])
    if vector.nnz == 0:
        return []
    scores = cosine_similarity(vector, index["matrix"]).ravel()
    order = scores.argsort()[::-1]
    results = []
    for position in order:
        score = float(scores[position])
        if score < min_score:
            break
        chunk = index["chunks"][int(position)]
        if allowed_kinds is not None and chunk.get("kind") not in allowed_kinds:
            continue
        results.append({**chunk, "relevance": round(score, 4)})
        if len(results) >= top_k:
            break
    return results


def main():
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)
    corpus = subparsers.add_parser("build-corpus")
    corpus.add_argument("--input", type=Path, default=ROOT / "data" / "mlops" / "observations.csv")
    corpus.add_argument("--output", type=Path, default=DEFAULT_CORPUS)
    index = subparsers.add_parser("build-index")
    index.add_argument("--input", type=Path, default=DEFAULT_CORPUS)
    index.add_argument("--output", type=Path, default=DEFAULT_INDEX)
    args = parser.parse_args()
    count = len(build_corpus(args.input, args.output)) if args.command == "build-corpus" else build_index(args.input, args.output)
    print(f"{args.command}: {count} éléments")


if __name__ == "__main__":
    main()
