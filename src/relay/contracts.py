"""Reuse the committed Phase 01 release, schema and row-count contracts."""

import csv
import hashlib
import json
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import pyarrow.parquet as pq

from .errors import RelayError


@dataclass(frozen=True)
class SourceFile:
    path: str
    sha256: str
    size: int
    table: str
    shift: str | None
    rows: int
    schema: tuple[tuple[str, str, bool], ...]
    url: str


@dataclass(frozen=True)
class Contract:
    dataset: str
    version: str
    archive_name: str
    archive_size: int
    archive_checksums: dict[str, str]
    files: tuple[SourceFile, ...]
    lock: dict[str, Any]

    @classmethod
    def load(cls, project: Path) -> "Contract":
        try:
            lock = json.loads((project / "provenance/dataset.lock.json").read_text())
            manifest = json.loads((project / "provenance/files.sha256.json").read_text())
            with (project / "reports/schemas.csv").open() as f:
                schema_rows = list(csv.DictReader(f))
            with (project / "reports/inventory.csv").open() as f:
                inventory = {r["path"]: r for r in csv.DictReader(f)}
            files = []
            for row in manifest:
                path = Path(row["path"])
                if path.is_absolute() or ".." in path.parts or path.parts[0] != "data":
                    raise ValueError("unsafe manifest path")
                relative = str(Path(*path.parts[1:]))
                item = inventory[relative]
                schema = tuple(
                    (s["column"], s["type"], s["nullable"] == "True")
                    for s in schema_rows
                    if s["path"] == relative
                )
                if not schema:
                    raise ValueError("missing schema contract")
                files.append(
                    SourceFile(
                        row["path"],
                        row["sha256"],
                        row["bytes"],
                        item["table"],
                        None if item["shift"] == "catalog" else item["shift"],
                        int(item["rows"]),
                        schema,
                        row["archive_url"],
                    )
                )
            if len({f.path for f in files}) != len(files):
                raise ValueError("duplicate manifest paths")
            return cls(
                lock["dataset"],
                lock["version"],
                lock["archive_name"],
                lock["bytes"],
                lock["checksums"],
                tuple(files),
                lock,
            )
        except (OSError, ValueError, KeyError) as exc:
            raise RelayError(
                "INVALID_CONTRACT",
                "Cannot load the Phase 01 input contract.",
                "Use an intact RELAY checkout and its committed provenance/reports.",
                project=str(project),
            ) from exc


def digest(path: Path, algorithm: str = "sha256") -> str:
    h = hashlib.new(algorithm)
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def verify_archive(root: Path, contract: Contract) -> None:
    archive = root / contract.archive_name
    if not archive.is_file():
        raise RelayError(
            "ARCHIVE_MISSING",
            "The pinned archive is required for ingestion.",
            "Run make download; pass the containing directory as --source.",
            path=str(archive),
        )
    for algorithm, expected in contract.archive_checksums.items():
        actual = digest(archive, algorithm)
        if actual != expected:
            raise RelayError(
                "ARCHIVE_CHECKSUM",
                "Pinned archive checksum does not match.",
                "Retain the rejected file for diagnosis and re-download from the locked KTH URL.",
                path=str(archive),
                algorithm=algorithm,
                expected=expected,
                actual=actual,
            )
    if archive.stat().st_size != contract.archive_size:
        raise RelayError("ARCHIVE_SIZE", "Pinned archive size differs.", "Run make download.")


def verify_file(path: Path, item: SourceFile) -> None:
    if not path.is_file() or path.is_symlink():
        raise RelayError(
            "SOURCE_MISSING",
            "Expected a regular Parquet file.",
            "Restore the pinned source; symlink inputs are not accepted.",
            path=str(path),
        )
    try:
        parquet = pq.ParquetFile(path)
        schema = tuple((f.name, str(f.type), f.nullable) for f in parquet.schema_arrow)
    except Exception as exc:
        raise RelayError(
            "PARQUET_INVALID",
            "Cannot read source Parquet metadata.",
            "Restore the file with make download.",
            path=str(path),
        ) from exc
    if schema != item.schema:
        raise RelayError(
            "SCHEMA_DRIFT",
            "Parquet schema differs from the reviewed contract.",
            "Do not silently coerce or union schemas. Review a new dataset/transform version.",
            path=item.path,
            expected=item.schema,
            actual=schema,
        )
    if parquet.metadata.num_rows != item.rows:
        raise RelayError(
            "ROW_COUNT_DRIFT",
            "Source row count differs from the pinned audit.",
            "Restore the reviewed dataset or review a new contract.",
            path=item.path,
        )
    actual = digest(path)
    if path.stat().st_size != item.size or actual != item.sha256:
        raise RelayError(
            "FILE_CHECKSUM",
            "Parquet bytes differ from the pinned manifest.",
            "Restore the file from the locked archive; ingestion has not been published.",
            path=item.path,
            expected=item.sha256,
            actual=actual,
        )


def verify_sources(root: Path, contract: Contract) -> None:
    verify_archive(root, contract)
    actual = {str(p.relative_to(root)) for p in (root / "data").rglob("*.parquet")}
    expected = {f.path for f in contract.files}
    if actual != expected:
        raise RelayError(
            "SOURCE_INVENTORY",
            "Parquet inventory differs from the pinned release.",
            "Restore the exact archive extraction; unrelated files must stay separate.",
            missing=sorted(expected - actual),
            unexpected=sorted(actual - expected),
        )
    for item in contract.files:
        verify_file(root / item.path, item)


def copy_verified(
    root: Path, staging: Path, contract: Contract, checkpoint: Callable[[str], None]
) -> None:
    """Copy and reverify bytes in the private generation, avoiding verify/use races."""
    for item in contract.files:
        destination = staging / "sources" / item.path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / item.path, destination)
        verify_file(destination, item)
        checkpoint("copied:" + item.path)
