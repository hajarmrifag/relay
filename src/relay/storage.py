"""Single writer, immutable reader generations, and crash-safe pointer publication."""

import fcntl
import json
import os
import shutil
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .contracts import digest
from .errors import RelayError


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def writer_lock(store: Path) -> Iterator[None]:
    store.mkdir(parents=True, exist_ok=True)
    with (store / "ingestion.lock").open("a+") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RelayError(
                "INGEST_BUSY",
                "Another process holds the store writer lock.",
                "Wait for it to finish; a crashed process releases its lock automatically.",
                store=str(store),
            ) from exc
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def recover_staging(store: Path) -> int:
    # Called only under writer_lock. Published generations are never removed.
    stages = list(store.glob(".staging-*"))
    for path in stages:
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
    for path in store.glob(".current-*.tmp"):
        path.unlink()
    return len(stages)


def current_generation(store: Path) -> tuple[Path, dict[str, Any]]:
    try:
        pointer = json.loads((store / "current.json").read_text())
        generation = pointer["generation"]
        if Path(generation).name != generation or not generation:
            raise ValueError("unsafe generation path")
        path = store / "generations" / generation
        manifest = json.loads((path / "manifest.json").read_text())
        if (
            manifest["generation"] != generation
            or manifest["fingerprint"] != pointer["fingerprint"]
        ):
            raise ValueError("pointer/manifest mismatch")
        return path, manifest
    except (OSError, KeyError, ValueError) as exc:
        raise RelayError(
            "STORE_UNAVAILABLE",
            "No readable published RELAY generation.",
            "Run relay ingest; an interrupted staging directory is never queryable.",
            store=str(store),
        ) from exc


def verify_generation(path: Path, manifest: dict[str, Any]) -> None:
    for relative, expected in manifest["artifacts"].items():
        item = Path(relative)
        if item.is_absolute() or ".." in item.parts:
            raise RelayError(
                "STORE_CORRUPT",
                "Unsafe artifact path in generation manifest.",
                "Rebuild with relay ingest --rebuild.",
            )
        file = path / item
        if not file.is_file() or digest(file) != expected:
            raise RelayError(
                "STORE_CORRUPT",
                "Published analytical artifact failed integrity verification.",
                "Rebuild with relay ingest --rebuild; existing readers remain on their pinned generation.",
                path=relative,
            )


def publish(store: Path, stage: Path, manifest: dict[str, Any]) -> Path:
    (stage / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    for file in stage.rglob("*"):
        if file.is_file():
            with file.open("rb") as f:
                os.fsync(f.fileno())
    for directory in sorted((p for p in stage.rglob("*") if p.is_dir()), reverse=True):
        fsync_dir(directory)
    fsync_dir(stage)
    generations = store / "generations"
    generations.mkdir(exist_ok=True)
    destination = generations / manifest["generation"]
    os.rename(stage, destination)
    fsync_dir(generations)
    pointer = store / (".current-" + uuid.uuid4().hex + ".tmp")
    with pointer.open("w") as f:
        json.dump({"generation": manifest["generation"], "fingerprint": manifest["fingerprint"]}, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(pointer, store / "current.json")
    fsync_dir(store)
    return destination
