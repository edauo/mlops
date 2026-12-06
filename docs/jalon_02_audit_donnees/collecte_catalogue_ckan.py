#!/usr/bin/env python3
"""Collecte paginée en lecture seule du catalogue CKAN officiel data.gov.ma.

Exécution : python collecte_catalogue_ckan.py [--output-dir DIR]
Sorties nouvelles, sans écrasement : package_search_UTC.json et .jsonl.
Le catalogue complet est conservé; le CSV d’audit peut ensuite être filtré par thèmes.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ENDPOINT = "https://data.gov.ma/data/api/3/action/package_search"
PAGE_SIZE = 100


def fetch(start: int, rows: int) -> dict:
    query = urllib.parse.urlencode({"q": "*:*", "start": start, "rows": rows})
    url = f"{ENDPOINT}?{query}"
    request = urllib.request.Request(url, headers={"User-Agent": "BeyondNumbersCatalogAudit/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        status = response.status
        final_url = response.geturl()
        body = response.read()
    if not final_url.startswith("https://data.gov.ma/"):
        raise RuntimeError(f"Redirection hors domaine officiel refusée: {final_url}")
    payload = json.loads(body)
    if status != 200 or payload.get("success") is not True:
        raise RuntimeError(f"Échec CKAN HTTP {status}, success={payload.get('success')!r}")
    result = payload.get("result")
    if not isinstance(result, dict) or not isinstance(result.get("results"), list):
        raise RuntimeError("Réponse CKAN sans result.results")
    return {"http_status": status, "final_url": final_url, "payload": payload}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    base = args.output_dir / f"package_search_{stamp}"
    json_path, jsonl_path = base.with_suffix(".json"), base.with_suffix(".jsonl")
    if json_path.exists() or jsonl_path.exists():
        raise FileExistsError("Refus d’écraser une collecte existante")

    try:
        first = fetch(0, PAGE_SIZE)
    except urllib.error.URLError as error:
        raise SystemExit(f"API CKAN officielle inaccessible (erreur réseau/DNS, aucune réponse HTTP): {error}") from error
    result = first["payload"]["result"]
    total = int(result["count"])
    packages = list(result["results"])
    start = len(packages)
    while start < total:
        try:
            page = fetch(start, PAGE_SIZE)
        except urllib.error.URLError as error:
            raise SystemExit(f"API CKAN inaccessible à start={start}; collecte incomplète, sorties non écrites: {error}") from error
        page_result = page["payload"]["result"]
        if int(page_result["count"]) != total:
            raise RuntimeError(f"Le total a changé pendant la collecte: {total} -> {page_result['count']}")
        rows = page_result["results"]
        if not rows:
            raise RuntimeError(f"Page vide avant la fin du catalogue (start={start}, count={total})")
        packages.extend(rows)
        start += len(rows)
        time.sleep(0.15)

    ids = [p.get("id") for p in packages]
    if len(packages) != total or len(ids) != len(set(ids)):
        raise RuntimeError(f"Pagination non complète ou identifiants dupliqués: {len(packages)}/{total}")
    envelope = {
        "collected_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "endpoint": ENDPOINT,
        "http_status_first_page": first["http_status"],
        "success": True,
        "count": total,
        "rows_per_page": PAGE_SIZE,
        "packages_collected": len(packages),
        "packages": packages,
    }
    json_path.write_text(json.dumps(envelope, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with jsonl_path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps({k: v for k, v in envelope.items() if k != "packages"}, ensure_ascii=False) + "\n")
        for package in packages:
            stream.write(json.dumps(package, ensure_ascii=False) + "\n")
    print(json.dumps({k: v for k, v in envelope.items() if k != "packages"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
