"""Atomic generation ingestion from the reviewed Parquet release."""

import hashlib
import json
import logging
import shutil
import uuid
from dataclasses import asdict
from importlib.resources import files
from pathlib import Path
from typing import Any, Callable

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

from . import SCHEMA_VERSION, TRANSFORM_VERSION, __version__
from .contracts import Contract, copy_verified, digest, verify_sources
from .db import connect, scalar
from .errors import RelayError
from .models import IngestResult
from .storage import current_generation, publish, recover_staging, verify_generation, writer_lock

LOG = logging.getLogger("relay")
OBSERVATIONS = {"dispatch_events", "robot_state_raw", "robot_state_cleaned"}
SNAPSHOTS = {"jobs", "operations", "kits"}


def event(name: str, **fields: Any) -> None:
    LOG.info(json.dumps({"event": name, **fields}, sort_keys=True))


def schema_sql(role: str) -> str:
    return files("relay").joinpath("sql", f"001_{role}.sql").read_text()


def fingerprint(contract: Contract) -> str:
    code = hashlib.sha256()
    for name in ["ingest.py", "contracts.py", "storage.py", "db.py", "__init__.py"]:
        code.update(files("relay").joinpath(name).read_bytes())
    for role in ["observations", "snapshots"]:
        code.update(schema_sql(role).encode())
    payload = {
        "contract": asdict(contract),
        "schema_version": SCHEMA_VERSION,
        "transform": TRANSFORM_VERSION,
        "code_sha256": code.hexdigest(),
        "duckdb": duckdb.__version__,
        "pyarrow": pa.__version__,
        "engine": __version__,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def initialize(conn: duckdb.DuckDBPyConnection, role: str, contract: Contract, fp: str) -> None:
    sql = schema_sql(role)
    conn.execute("BEGIN TRANSACTION")
    conn.execute(sql)
    metadata = {
        "role": role,
        "schema_version": str(SCHEMA_VERSION),
        "transform_version": TRANSFORM_VERSION,
        "dataset": contract.dataset,
        "dataset_version": contract.version,
        "fingerprint": fp,
        "archive_sha256": contract.archive_checksums["sha256"],
    }
    conn.executemany("INSERT INTO provenance.metadata VALUES (?, ?)", list(metadata.items()))
    conn.execute(
        "INSERT INTO provenance.schema_migrations VALUES (?, ?)",
        [SCHEMA_VERSION, hashlib.sha256(sql.encode()).hexdigest()],
    )
    conn.executemany(
        "INSERT INTO provenance.files VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                f.path,
                f.sha256,
                f.size,
                f.table,
                f.shift,
                f.rows,
                f.url,
                "excluded_qa_labels" if f.table == "qa" else "source_evidence",
            )
            for f in contract.files
        ],
    )


def validate(conn: duckdb.DuckDBPyConnection, role: str, other_path: Path | None = None) -> None:
    def require_zero(sql: str, check: str) -> None:
        n = scalar(conn, sql)
        if n:
            raise RelayError(
                "RELATIONAL_INTEGRITY",
                "Analytical validation failed.",
                "Inspect the named contract check; do not publish partial or repaired data.",
                check=check,
                violations=n,
            )

    if role == "snapshots":
        require_zero(
            "SELECT count(*) FROM source.operations o ANTI JOIN source.jobs j ON o.job_id=j.id AND o.shift=j.shift",
            "operation_job",
        )
        require_zero(
            "SELECT count(*) FROM analytical.job_membership m ANTI JOIN source.operations o ON m.operation_id=o.id AND m.job_id=o.job_id AND m.shift=o.shift",
            "job_membership",
        )
        require_zero(
            "SELECT count(*) FROM source.operations o ANTI JOIN analytical.job_membership m ON m.operation_id=o.id AND m.job_id=o.job_id AND m.shift=o.shift",
            "reverse_job_membership",
        )
        require_zero(
            "SELECT count(*) FROM (SELECT job_id,operation_id,count(*) n FROM analytical.job_membership GROUP BY ALL HAVING n<>1)",
            "duplicate_membership",
        )
        require_zero(
            "SELECT count(*) FROM analytical.jobs j ANTI JOIN source.kits k ON j.kit_id=k.kit_id WHERE j.kit_id IS NOT NULL",
            "job_kit",
        )
        require_zero(
            "SELECT count(*) FROM analytical.dependencies d ANTI JOIN source.operations o ON d.predecessor_id=o.id AND d.shift=o.shift",
            "dependency_reference",
        )
        require_zero(
            "SELECT count(*) FROM analytical.dependencies d JOIN source.operations p ON d.predecessor_id=p.id JOIN source.operations o ON d.operation_id=o.id WHERE d.dependency_type<>'FINISH_TO_START' OR p.finish_time>o.start_time",
            "dependency_order",
        )
        edges = conn.execute(
            "SELECT predecessor_id,operation_id FROM analytical.dependencies"
        ).fetchall()
        adjacency: dict[str, list[str]] = {}
        indegree: dict[str, int] = {}
        for a, b in edges:
            adjacency.setdefault(a, []).append(b)
            indegree.setdefault(a, 0)
            indegree[b] = indegree.get(b, 0) + 1
        pending = [n for n, d in indegree.items() if not d]
        while pending:
            for successor in adjacency.get(pending.pop(), []):
                indegree[successor] -= 1
                if not indegree[successor]:
                    pending.append(successor)
        if any(indegree.values()):
            raise RelayError(
                "DEPENDENCY_CYCLE",
                "Dependency graph is cyclic.",
                "Review the source/contract; cyclic dependencies cannot be published.",
            )
    else:
        if other_path is None:
            raise ValueError("snapshot validation path required")
        conn.execute("ATTACH ? AS validation_snapshots (READ_ONLY)", [str(other_path)])
        require_zero(
            "SELECT count(*) FROM source.dispatch_events e ANTI JOIN validation_snapshots.source.operations o ON e.operation_id=o.id AND e.shift=o.shift WHERE e.operation_id IS NOT NULL",
            "event_operation",
        )
        conn.execute("DETACH validation_snapshots")
        for name in OBSERVATIONS:
            require_zero(
                f"SELECT count(*) FROM source.{name} WHERE created_at IS NULL",
                name + ":observed_at",
            )
        require_zero(
            "SELECT count(*) FROM source.robot_state_cleaned c ANTI JOIN source.robot_state_raw r ON c.id=r.id AND c.shift=r.shift",
            "cleaned_raw_reference",
        )
        require_zero(
            "SELECT count(*) FROM source.robot_state_cleaned WHERE tl_charge_state NOT BETWEEN 0 AND 100 OR tr_charge_state NOT BETWEEN 0 AND 100 OR bl_charge_state NOT BETWEEN 0 AND 100 OR br_charge_state NOT BETWEEN 0 AND 100",
            "cleaned_soc_range",
        )


def ingest(
    source: Path,
    store: Path,
    contract: Contract,
    *,
    rebuild: bool = False,
    checkpoint: Callable[[str], None] | None = None,
) -> IngestResult:
    """Verify, stage, validate and atomically publish. Checkpoints support controlled failure tests."""
    source, store = source.resolve(), store.resolve()
    notify = checkpoint or (lambda _stage: None)
    fp = fingerprint(contract)
    stage: Path | None = None
    connections: list[duckdb.DuckDBPyConnection] = []
    with writer_lock(store):
        recovered = recover_staging(store)
        event("ingest_started", fingerprint=fp, source=str(source), recovered_stages=recovered)
        verify_sources(source, contract)
        notify("verified")
        if not rebuild and (store / "current.json").exists():
            current, previous = current_generation(store)
            if previous["fingerprint"] == fp:
                verify_generation(current, previous)
                event("ingest_reused", generation=previous["generation"])
                return IngestResult(
                    previous["generation"], fp, True, previous["counts"], previous["source_bytes"]
                )
        generation = fp[:16] + "-" + uuid.uuid4().hex[:12]
        stage = store / (".staging-" + uuid.uuid4().hex)
        stage.mkdir()
        try:
            copy_verified(source, stage, contract, notify)
            conns = {
                role: connect(stage / (role + ".duckdb")) for role in ["observations", "snapshots"]
            }
            connections.extend(conns.values())
            for role, conn in conns.items():
                initialize(conn, role, contract, fp)
            for item in contract.files:
                if item.table == "qa":
                    continue
                role = "observations" if item.table in OBSERVATIONS else "snapshots"
                conn = conns[role]
                table = pq.read_table(stage / "sources" / item.path)
                if item.table.startswith("robot_state_"):
                    index = table.schema.get_field_index("next_goal_timestamp")
                    ns = table["next_goal_timestamp"].cast(pa.int64())
                    table = table.set_column(index, "next_goal_epoch_ns", ns)
                table = table.append_column(
                    "_source_row", pa.array(range(table.num_rows), type=pa.int64())
                )
                conn.register("input_parquet", table)
                columns = [f'"{c}"' for c in table.column_names if c != "_source_row"]
                sql = f"INSERT INTO source.{item.table} SELECT {', '.join(columns)}, ?, ?, ?, ?, ?, _source_row, ? FROM input_parquet"
                conn.execute(
                    sql,
                    [
                        contract.dataset,
                        contract.version,
                        item.shift,
                        item.path,
                        item.sha256,
                        TRANSFORM_VERSION,
                    ],
                )
                conn.unregister("input_parquet")
                event(
                    "file_loaded",
                    table=item.table,
                    shift=item.shift,
                    rows=item.rows,
                    sha256=item.sha256,
                )
                notify("loaded:" + item.path)
            # Typed diagnostic projections were initialized empty; materialize only after all sources load.
            for variant in ["raw", "cleaned"]:
                conns["observations"].execute(
                    f"INSERT INTO analytical.diagnostics_{variant} SELECT r.id, r.created_at, d.key::BIGINT, d.value->>'name', d.value->>'level', d.value->>'message', d.value->>'hardwareId', d.value->'values', r.dataset_id, r.dataset_version, r.shift, r.source_file, r.source_sha256, r.source_row, r.transform_version FROM source.robot_state_{variant} r, json_each(r.diagnostics, '$.statuses') d"
                )
            validate(conns["snapshots"], "snapshots")
            conns["snapshots"].execute("COMMIT")
            conns["snapshots"].close()
            connections.remove(conns["snapshots"])
            validate(conns["observations"], "observations", stage / "snapshots.duckdb")
            counts: dict[str, int] = {}
            for role, names in [("observations", OBSERVATIONS), ("snapshots", SNAPSHOTS)]:
                conn = (
                    conns[role]
                    if role == "observations"
                    else connect(stage / "snapshots.duckdb", read_only=True)
                )
                for name in sorted(names):
                    counts[name] = scalar(conn, f"SELECT count(*) FROM source.{name}")
                    expected = sum(f.rows for f in contract.files if f.table == name)
                    if counts[name] != expected:
                        raise RelayError(
                            "OUTPUT_COUNT",
                            "Loaded count differs from the verified inputs.",
                            "Re-run ingestion; inspect structured file_loaded logs.",
                            table=name,
                            expected=expected,
                            actual=counts[name],
                        )
                if role == "snapshots":
                    conn.close()
            for variant in ["raw", "cleaned"]:
                counts["diagnostics_" + variant] = scalar(
                    conns["observations"], f"SELECT count(*) FROM analytical.diagnostics_{variant}"
                )
            conns["observations"].execute("COMMIT")
            conns["observations"].close()
            connections.clear()
            notify("validated")
            artifacts = {
                str(p.relative_to(stage)): digest(p)
                for p in sorted(stage.rglob("*"))
                if p.is_file()
            }
            manifest = {
                "generation": generation,
                "fingerprint": fp,
                "dataset": contract.dataset,
                "dataset_version": contract.version,
                "schema_version": SCHEMA_VERSION,
                "transform_version": TRANSFORM_VERSION,
                "engine_version": __version__,
                "duckdb_version": duckdb.__version__,
                "pyarrow_version": pa.__version__,
                "archive_sha256": contract.archive_checksums["sha256"],
                "source_bytes": sum(f.size for f in contract.files),
                "counts": counts,
                "files": [asdict(f) for f in contract.files],
                "artifacts": artifacts,
            }
            notify("before_publish")
            publish(store, stage, manifest)
            event("ingest_published", generation=generation, counts=counts)
            return IngestResult(generation, fp, False, counts, manifest["source_bytes"])
        except BaseException as exc:
            for conn in connections:
                conn.close()
            if stage.exists():
                shutil.rmtree(stage)
            try:
                advanced = (
                    json.loads((store / "current.json").read_text())["generation"] == generation
                )
            except OSError, ValueError, KeyError:
                advanced = False
            event("ingest_aborted", error_type=type(exc).__name__, published=advanced)
            if advanced:
                raise RelayError(
                    "PUBLICATION_UNCERTAIN",
                    "The complete generation is visible, but publication durability was not confirmed.",
                    "Inspect current.json and re-run verified ingestion. Never delete the visible generation or infer a rollback from this error.",
                    generation=generation,
                    detail=str(exc),
                    published=True,
                ) from exc
            if isinstance(exc, (RelayError, KeyboardInterrupt, SystemExit)):
                raise
            raise RelayError(
                "INGEST_FAILED",
                "Generation was not published; previous readers are unchanged.",
                "Inspect the underlying error and retry. Orphan staging is recovered automatically.",
                error=str(exc),
            ) from exc
