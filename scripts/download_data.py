"""Download only the locked archival release; verify and safely extract outside Git history."""

import argparse
import hashlib
import json
import zipfile
from pathlib import Path

from verify_sources import fetch


def digest(path, algorithm="sha256"):
    h = hashlib.new(algorithm)
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def extract(archive, destination):
    with zipfile.ZipFile(archive) as z:
        for item in z.infolist():
            p = Path(item.filename)
            if (
                p.is_absolute()
                or ".." in p.parts
                or (item.external_attr >> 16) & 0o170000 == 0o120000
            ):
                raise ValueError("Unsafe ZIP entry: " + item.filename)
        z.extractall(destination)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--destination", default=".local/datasets/moroop-1.1.0")
    args = ap.parse_args()
    lock = json.loads(Path("provenance/dataset.lock.json").read_text())
    root = Path(args.destination)
    root.mkdir(parents=True, exist_ok=True)
    archive = root / lock["archive_name"]
    if not archive.exists():
        fetch(lock["url"], archive)
    for algorithm, expected in lock["checksums"].items():
        if digest(archive, algorithm) != expected:
            raise ValueError(f"{algorithm} checksum mismatch; refusing extraction")
    extract(archive, root)
    rows = []
    for p in sorted(root.rglob("*")):
        if p.is_file() and p != archive and "__MACOSX" not in p.parts and p.name != ".DS_Store":
            rows.append(
                dict(
                    path=str(p.relative_to(root)),
                    bytes=p.stat().st_size,
                    sha256=digest(p),
                    archive_url=lock["url"],
                )
            )
    target = Path("provenance/files.sha256.json")
    if target.exists() and json.loads(target.read_text()) != rows:
        raise ValueError("Extracted inventory differs from committed manifest")
    target.write_text(json.dumps(rows, indent=2) + "\n")
    print(
        json.dumps(
            {
                "archive_bytes": archive.stat().st_size,
                "archive_sha256": digest(archive),
                "files": len(rows),
                "parquet_files": sum(r["path"].endswith(".parquet") for r in rows),
            },
            indent=2,
        )
    )
