"""Measured software performance; never robotics reliability or prediction scores."""

import argparse
import json
import os
import platform
import resource
import statistics
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable

import duckdb
import pyarrow

from . import __version__
from .contracts import Contract
from .errors import RelayError
from .ingest import ingest
from .query import HistoricalEngine, SnapshotEngine
from .storage import current_generation

CUTOFF = "2026-08-01T00:10:00Z"
QUERIES = (
    "operation_history",
    "timeouts",
    "denied_starts",
    "diagnostic_lookup",
    "dependency_graph",
)


def open_query(
    store: Path, name: str
) -> tuple[HistoricalEngine | SnapshotEngine, Callable[[], int]]:
    if name in ("operation_history", "diagnostic_lookup"):
        reader = HistoricalEngine(store, CUTOFF)
        if name == "operation_history":
            return reader, lambda: len(
                reader.operation_history(
                    "2026_07_29_morning", "5cb16259-896d-4bac-93b0-ea40080f5ef8"
                ).events
            )
        return reader, lambda: len(
            reader.diagnostics(
                "2026_07_27_evening", "cleaned", name="/Network/MQTT client", level="Error"
            ).items
        )
    snapshots = SnapshotEngine(store)
    if name == "dependency_graph":
        return snapshots, lambda: len(
            snapshots.dependencies("2026_07_27_evening", "26515ac5-cdb6-4001-aca2-5ecc89466bdf")
        )
    return snapshots, lambda: len(snapshots.investigate(name, CUTOFF).rows)


def worker(store: Path, query: str) -> dict[str, Any]:
    start = time.perf_counter_ns()
    reader, run = open_query(store, query)
    opened = time.perf_counter_ns()
    with reader:
        count = run()
        end = time.perf_counter_ns()
    return {
        "open_and_integrity_ms": (opened - start) / 1e6,
        "query_and_dto_ms": (end - opened) / 1e6,
        "result_count": count,
    }


def samples(values: list[float]) -> dict[str, Any]:
    return {
        "samples_ms": values,
        "runs": len(values),
        "min_ms": min(values),
        "median_ms": statistics.median(values),
        "max_ms": max(values),
    }


def hardware() -> dict[str, Any]:
    data: dict[str, Any] = {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "logical_cpus": os.cpu_count(),
    }
    if sys.platform == "darwin":
        for field, key in [
            ("cpu", "machdep.cpu.brand_string"),
            ("physical_memory_bytes", "hw.memsize"),
            ("physical_cpus", "hw.physicalcpu"),
        ]:
            proc = subprocess.run(["sysctl", "-n", key], text=True, capture_output=True)
            data[field] = proc.stdout.strip() if proc.returncode == 0 else "unavailable"
    else:
        try:
            lines = Path("/proc/cpuinfo").read_text().splitlines()
            data["cpu"] = next(
                line.split(":", 1)[1].strip() for line in lines if line.startswith("model name")
            )
            data["physical_memory_bytes"] = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
        except OSError, ValueError, StopIteration:
            data["cpu"] = "unavailable"
    return data


def benchmark(
    source: Path, store: Path, contract: Contract, *, runs: int = 3, warm_runs: int = 5
) -> dict[str, Any]:
    if not 1 <= runs <= 20 or not 1 <= warm_runs <= 100:
        raise RelayError(
            "INVALID_BENCHMARK_RUNS",
            "Benchmark repetition count is outside the supported range.",
            "Use --runs 1..20 and --warm-runs 1..100.",
        )
    ingestion = []
    idempotent = []
    result = None
    for _ in range(runs):
        start = time.perf_counter_ns()
        result = ingest(source, store, contract, rebuild=True)
        end = time.perf_counter_ns()
        ingestion.append((end - start) / 1e6)
        start = time.perf_counter_ns()
        repeated = ingest(source, store, contract)
        end = time.perf_counter_ns()
        if not repeated.reused or repeated.counts != result.counts:
            raise RuntimeError("benchmark idempotency invariant failed")
        idempotent.append((end - start) / 1e6)
    query_results = {}
    for name in QUERIES:
        cold = []
        process_wall = []
        for _ in range(runs):
            start = time.perf_counter_ns()
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "relay.benchmark",
                    "--worker",
                    "--store",
                    str(store.resolve()),
                    "--query",
                    name,
                ],
                text=True,
                capture_output=True,
                check=True,
            )
            process_wall.append((time.perf_counter_ns() - start) / 1e6)
            cold.append(json.loads(proc.stdout))
        reader, run = open_query(store, name)
        warm = []
        with reader:
            expected = run()  # untimed warm-up, excluded
            for _ in range(warm_runs):
                start = time.perf_counter_ns()
                count = run()
                end = time.perf_counter_ns()
                if count != expected:
                    raise RuntimeError("benchmark query count changed")
                warm.append((end - start) / 1e6)
        if any(r["result_count"] != expected for r in cold):
            raise RuntimeError("cold/warm query count disagreement")
        query_results[name] = {
            "result_count": expected,
            "process_cold": cold,
            "process_wall": samples(process_wall),
            "warm_query": samples(warm),
        }
    path, manifest = current_generation(store)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    peak_bytes = peak if sys.platform == "darwin" else peak * 1024
    return {
        "measured_at_utc": datetime.now(UTC).isoformat(),
        "kind": "software_performance_measurement_not_robot_metrics",
        "hardware": hardware(),
        "software": {
            "python": platform.python_version(),
            "duckdb": duckdb.__version__,
            "pyarrow": pyarrow.__version__,
            "relay": __version__,
        },
        "method": {
            "clock": "time.perf_counter_ns monotonic wall clock",
            "threads": 2,
            "ingestion": "new immutable generation each run in this process, including verification, copy, normalization, validation, commits, integrity hashes and fsync publication",
            "idempotent": "verified reuse including source verification and published artifact hashes; no duplicate loading",
            "process_cold": "new interpreter and DuckDB connection per query/sample; open_and_integrity_ms excludes interpreter startup, process_wall includes it; query_and_dto_ms starts after opening",
            "warm": "one excluded warm-up then repeated query/DTO construction in same connection",
            "os_cache": "NOT flushed or controlled. Verification reads files and warms OS caches. No OS-cache-cold timing is claimed.",
            "isolation": "single local writer; background host load not controlled; small campaign, not a scalability benchmark",
            "cutoff": CUTOFF,
        },
        "input": {
            "dataset": contract.dataset,
            "version": contract.version,
            "archive_bytes": contract.archive_size,
            "parquet_files": len(contract.files),
            "parquet_bytes": sum(f.size for f in contract.files),
            "archive_sha256": contract.archive_checksums["sha256"],
            "fingerprint": manifest["fingerprint"],
        },
        "output": {
            "counts": manifest["counts"],
            "database_bytes": {
                n: (path / (n + ".duckdb")).stat().st_size for n in ["observations", "snapshots"]
            },
            "peak_process_rss_bytes": peak_bytes,
        },
        "ingestion": samples(ingestion),
        "verified_idempotent_reuse": samples(idempotent),
        "queries": query_results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--store", type=Path, required=True)
    parser.add_argument("--query", choices=QUERIES, required=True)
    args = parser.parse_args()
    print(json.dumps(worker(args.store, args.query)))
