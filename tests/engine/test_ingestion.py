"""Real-data ingestion plus clearly labelled controlled software failure scenarios."""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from relay.contracts import digest, verify_file
from relay.errors import RelayError
from relay.ingest import ingest
from relay.query import HistoricalEngine
from relay.storage import current_generation, verify_generation, writer_lock

END = "2026-08-01T00:10:00Z"


def software_fixture_clone(source, destination):
    """Hard-link unchanged bytes; every mutation unlinks first, never edits the real source."""
    for file in source.rglob("*"):
        if file.is_file():
            target = destination / file.relative_to(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            os.link(file, target)
    return destination


def test_repeat_ingestion_is_verified_and_idempotent(engine_store, source, contract):
    pointer = (engine_store / "current.json").read_bytes()
    first = ingest(source, engine_store, contract)
    second = ingest(source, engine_store, contract)
    assert first.reused and second.reused
    assert first.generation == second.generation and first.counts == second.counts
    assert first.counts["operations"] == 4815
    assert first.counts["robot_state_raw"] == 140386
    assert first.counts["robot_state_cleaned"] == 137427
    assert first.counts["diagnostics_raw"] == 2391072
    assert first.counts["diagnostics_cleaned"] == 2340883
    assert (engine_store / "current.json").read_bytes() == pointer
    path, manifest = current_generation(engine_store)
    verify_generation(path, manifest)


def test_published_readers_remain_pinned_during_atomic_rebuild(engine_store, source, contract):
    with HistoricalEngine(engine_store, END) as old:
        before = old.events("2026_07_27_morning", limit=3)
        result = ingest(source, engine_store, contract, rebuild=True)
        assert result.generation != old.generation
        assert old.events("2026_07_27_morning", limit=3) == before
        with HistoricalEngine(engine_store, END) as new:
            assert new.generation == result.generation
            assert new.events("2026_07_27_morning", limit=3) == before


@pytest.mark.parametrize("point", ["loaded:", "before_publish"])
def test_controlled_software_interruption_never_publishes_partial_data(
    engine_store, source, contract, point
):
    before = (engine_store / "current.json").read_bytes()

    def fail(stage):
        if stage.startswith(point):
            raise RuntimeError("CONTROLLED SOFTWARE TEST FAILURE")

    with pytest.raises(RelayError) as error:
        ingest(source, engine_store, contract, rebuild=True, checkpoint=fail)
    assert error.value.code == "INGEST_FAILED"
    assert (engine_store / "current.json").read_bytes() == before
    assert not list(engine_store.glob(".staging-*"))
    assert ingest(source, engine_store, contract).reused


def test_real_sigkill_releases_writer_lock_and_recovers_orphan_staging(
    engine_store, source, contract, tmp_path
):
    before = (engine_store / "current.json").read_bytes()
    marker = tmp_path / "software-test-checkpoint"
    # This helper is exclusively a controlled software crash test, never an operational input.
    program = """
import time
from pathlib import Path
from relay.ingest import ingest
from relay.contracts import Contract
import sys
def checkpoint(stage):
    if stage.startswith("loaded:"):
        Path(sys.argv[4]).write_text("paused after loading actual source into unpublished staging")
        while True: time.sleep(0.1)
ingest(Path(sys.argv[1]),Path(sys.argv[2]),Contract.load(Path(sys.argv[3])),rebuild=True,checkpoint=checkpoint)
"""
    proc = subprocess.Popen(
        [
            sys.executable,
            "-c",
            program,
            str(source),
            str(engine_store),
            str(Path.cwd()),
            str(marker),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 30
        while not marker.exists() and proc.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert marker.exists(), proc.communicate(timeout=2)
        assert (engine_store / "current.json").read_bytes() == before
        proc.kill()
        proc.wait(timeout=10)
        assert list(engine_store.glob(".staging-*"))
        assert ingest(source, engine_store, contract).reused
        assert not list(engine_store.glob(".staging-*"))
        assert (engine_store / "current.json").read_bytes() == before
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=10)


def test_concurrent_writer_is_rejected(engine_store, source, contract):
    with writer_lock(engine_store):
        with pytest.raises(RelayError) as error:
            ingest(source, engine_store, contract)
    assert error.value.code == "INGEST_BUSY"


def test_corrupt_archive_is_rejected_without_touching_published_data(
    engine_store, source, contract, tmp_path
):
    clone = software_fixture_clone(source, tmp_path / "controlled-corrupt-archive")
    archive = clone / contract.archive_name
    archive.unlink()
    archive.write_bytes(b"CONTROLLED SOFTWARE CORRUPTION FIXTURE")
    pointer = (engine_store / "current.json").read_bytes()
    with pytest.raises(RelayError) as error:
        ingest(clone, engine_store, contract)
    assert error.value.code == "ARCHIVE_CHECKSUM"
    assert (engine_store / "current.json").read_bytes() == pointer
    assert digest(source / contract.archive_name) == contract.archive_checksums["sha256"]


def test_valid_parquet_with_corrupted_values_is_rejected(engine_store, source, contract, tmp_path):
    clone = software_fixture_clone(source, tmp_path / "controlled-corrupt-file")
    item = contract.files[0]
    table = pq.read_table(source / item.path)
    index = table.schema.get_field_index("id")
    values = table["id"].to_pylist()
    values[0] = "CONTROLLED SOFTWARE CORRUPTION FIXTURE"
    mutated = table.set_column(
        index, table.schema.field(index), pa.array(values, type=table.schema.field(index).type)
    )
    path = clone / item.path
    path.unlink()
    pq.write_table(mutated, path)
    with pytest.raises(RelayError) as error:
        ingest(clone, engine_store, contract)
    assert error.value.code == "FILE_CHECKSUM"
    verify_file(source / item.path, item)


def test_schema_drift_rejected_even_for_well_formed_parquet(
    engine_store, source, contract, tmp_path
):
    clone = software_fixture_clone(source, tmp_path / "controlled-schema-drift")
    item = contract.files[0]
    table = pq.read_table(source / item.path)
    index = table.schema.get_field_index("id")
    mutated = table.set_column(index, "id", table["id"].cast(pa.binary()))
    path = clone / item.path
    path.unlink()
    pq.write_table(mutated, path)
    with pytest.raises(RelayError) as error:
        ingest(clone, engine_store, contract)
    assert error.value.code == "SCHEMA_DRIFT"
    verify_file(source / item.path, item)


def test_inventory_drift_rejected(engine_store, source, contract, tmp_path):
    clone = software_fixture_clone(source, tmp_path / "controlled-inventory-drift")
    (clone / "data" / "unexpected-software-fixture.parquet").write_bytes(b"not operational data")
    with pytest.raises(RelayError) as error:
        ingest(clone, engine_store, contract)
    assert error.value.code == "SOURCE_INVENTORY"


def test_modified_output_generation_is_rejected_on_reuse(engine_store, source, contract, tmp_path):
    # Deliberately corrupt only a copied generation manifest, never the published test store.
    target = tmp_path / "controlled-store"
    target.mkdir()
    (target / "generations").mkdir()
    generation, manifest = current_generation(engine_store)
    local = target / "generations" / generation.name
    local.mkdir()
    bad = dict(manifest)
    bad["artifacts"] = {"observations.duckdb": "0" * 64}
    (local / "manifest.json").write_text(json.dumps(bad))
    (local / "observations.duckdb").write_bytes(b"CONTROLLED CORRUPTION")
    (target / "current.json").write_bytes((engine_store / "current.json").read_bytes())
    with pytest.raises(RelayError) as error:
        ingest(source, target, contract)
    assert error.value.code == "STORE_CORRUPT"


def test_metadata_schema_versions_and_source_hashes(engine_store, contract):
    from relay.db import connect

    path, manifest = current_generation(engine_store)
    assert manifest["schema_version"] == 1 and manifest["transform_version"] == "relay-moroop-2.0.0"
    for name in ["observations", "snapshots"]:
        with connect(path / (name + ".duckdb"), read_only=True) as conn:
            assert (
                conn.execute("SELECT count(*) FROM provenance.schema_migrations").fetchone()[0] == 1
            )
            expected = {(f.path, f.sha256, f.rows) for f in contract.files}
            assert (
                set(conn.execute("SELECT path,sha256,row_count FROM provenance.files").fetchall())
                == expected
            )


def test_controlled_post_pointer_fsync_failure_reports_uncertain_publication(
    engine_store, source, contract, monkeypatch
):
    """Controlled software I/O failure; not a robot or operational incident."""
    import relay.storage as storage

    original = storage.fsync_dir
    old = current_generation(engine_store)[1]["generation"]

    def fail_final_directory_sync(path):
        if path == engine_store.resolve():
            raise OSError("CONTROLLED SOFTWARE FSYNC FAILURE")
        original(path)

    with monkeypatch.context() as m:
        m.setattr(storage, "fsync_dir", fail_final_directory_sync)
        with pytest.raises(RelayError) as error:
            ingest(source, engine_store, contract, rebuild=True)
        assert error.value.code == "PUBLICATION_UNCERTAIN" and error.value.context["published"]
    path, manifest = current_generation(engine_store)
    assert manifest["generation"] != old
    verify_generation(path, manifest)
    assert ingest(source, engine_store, contract).reused
