"""Rebuild a portable DVC local remote for the certified Gold snapshot."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

EXPECTED = "179edad9d1eb67091c624cf3aa2f1464.dir"


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def put_object(remote: Path, checksum: str, source: Path) -> None:
    destination = remote / "files" / "md5" / checksum[:2] / checksum[2:]
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if md5_file(destination) != checksum.removesuffix(".dir"):
            raise ValueError(f"Objet DVC déjà présent mais invalide : {destination}")
        return
    shutil.copyfile(source, destination)


def build(snapshot: Path, remote: Path) -> tuple[str, int, int]:
    files = sorted((p for p in snapshot.rglob("*") if p.is_file()), key=lambda p: p.relative_to(snapshot).as_posix())
    manifest = []
    total = 0
    for path in files:
        checksum = md5_file(path)
        relpath = path.relative_to(snapshot).as_posix()
        manifest.append({"md5": checksum, "relpath": relpath})
        put_object(remote, checksum, path)
        total += path.stat().st_size
    payload = json.dumps(manifest, sort_keys=True).encode("utf-8")
    directory_hash = hashlib.md5(payload).hexdigest() + ".dir"
    if directory_hash != EXPECTED:
        raise ValueError(f"Pointeur Gold inattendu : {directory_hash}, attendu {EXPECTED}")
    directory_object = remote / "files" / "md5" / directory_hash[:2] / directory_hash[2:]
    directory_object.parent.mkdir(parents=True, exist_ok=True)
    directory_object.write_bytes(payload)
    return directory_hash, len(files), total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--remote", type=Path, required=True)
    args = parser.parse_args()
    snapshot = args.snapshot.resolve()
    remote = args.remote.resolve()
    actual, nfiles, total = build(snapshot, remote)
    print(f"DVC directory hash: {actual}; files: {nfiles}; bytes: {total}")


if __name__ == "__main__":
    main()
