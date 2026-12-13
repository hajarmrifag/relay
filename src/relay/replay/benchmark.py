"""Actual replay benchmarks with paired baseline/checkpoint workloads and isolated memory probes."""

import argparse
import gc
import json
import platform
import resource
import statistics
import subprocess
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Any

import duckdb
import pyarrow

from .. import __version__
from ..benchmark import hardware
from ..storage import current_generation
from .session import ReplaySession

SHIFT = "2026_07_31_morning"


def describe(samples: list[float]) -> dict[str, Any]:
    ordered = sorted(samples)
    result = {
        "samples_ms": samples,
        "n": len(samples),
        "min_ms": min(samples),
        "median_ms": statistics.median(samples),
        "max_ms": max(samples),
    }
    if len(samples) >= 100:
        result["empirical_p95_ms"] = ordered[round(0.95 * (len(ordered) - 1))]
    return result


def memory_probe(store: Path, interval: int) -> dict[str, Any]:
    factor = 1 if sys.platform == "darwin" else 1024
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * factor
    tracemalloc.start()
    with ReplaySession(store, SHIFT, "raw", checkpoint_interval=interval) as s:
        s.seek(s.end)
        current, peak = tracemalloc.get_traced_memory()
        result = {
            "peak_process_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * factor,
            "pre_session_process_peak_rss_bytes": before,
            "python_traced_current_bytes": current,
            "python_traced_peak_bytes": peak,
            "checkpoints": len(s._checkpoints),
            "dispatch_records": len(s._events),
            "robot_records": len(s._robot_rows),
        }
    tracemalloc.stop()
    return result


def benchmark_replay(store: Path, *, runs: int = 3, seek_samples: int = 120) -> dict[str, Any]:
    if not 1 <= runs <= 20 or not 10 <= seek_samples <= 1000:
        raise ValueError("runs 1..20 and seek_samples 10..1000 required")
    generation_path, manifest = current_generation(store)
    configs = {}
    for interval in (0, 128):
        initialization = []
        sequential = []
        forward = []
        backward = []
        frames = []
        timeline = []
        for _ in range(runs):
            gc.collect()
            start = time.perf_counter_ns()
            with ReplaySession(store, SHIFT, "raw", checkpoint_interval=interval) as s:
                opened = time.perf_counter_ns()
                initialization.append((opened - start) / 1e6)
                start = time.perf_counter_ns()
                s.seek(s.end)
                elapsed = (time.perf_counter_ns() - start) / 1e6
                sequential.append(
                    {
                        "milliseconds": elapsed,
                        "dispatch_events": len(s._events),
                        "events_per_second": len(s._events) / (elapsed / 1000),
                    }
                )
                # Identical real timestamp targets in both configurations; paired low/high seeks.
                n = len(s._times)
                for i in range(seek_samples):
                    low = s._times[(i * 7919) % (n // 2)]
                    high = s._times[n // 2 + (i * 3571) % (n - n // 2)]
                    s.seek(s.end)
                    start = time.perf_counter_ns()
                    s.seek(low)
                    backward.append((time.perf_counter_ns() - start) / 1e6)
                    start = time.perf_counter_ns()
                    s.seek(high)
                    forward.append((time.perf_counter_ns() - start) / 1e6)
                for i in range(200):
                    # Diverse actual recorded times; movement is untimed for this frame-only metric.
                    s.seek(s._times[(i * 3571) % len(s._times)])
                    start = time.perf_counter_ns()
                    s.frame()
                    frames.append((time.perf_counter_ns() - start) / 1e6)
                # Complete traversal of recorded timestamp batches, not nominal 1 Hz samples.
                s.reset()
                start = time.perf_counter_ns()
                for _ in s._times:
                    s.step_forward()
                elapsed = (time.perf_counter_ns() - start) / 1e6
                timeline.append(
                    {
                        "milliseconds": elapsed,
                        "timestamp_batches": len(s._times),
                        "batches_per_second": len(s._times) / (elapsed / 1000),
                    }
                )
        worker = subprocess.run(
            [
                sys.executable,
                "-m",
                "relay.replay.benchmark",
                "--memory",
                "--store",
                str(store.resolve()),
                "--interval",
                str(interval),
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        configs[str(interval)] = {
            "initialization": describe(initialization),
            "sequential_dispatch_reduction": sequential,
            "forward_seek": describe(forward),
            "backward_seek": describe(backward),
            "frame_generation": describe(frames),
            "sequential_timeline_frames": timeline,
            "memory_separate_process": json.loads(worker.stdout),
        }
    speedup = (
        configs["0"]["backward_seek"]["median_ms"] / configs["128"]["backward_seek"]["median_ms"]
    )
    return {
        "hardware": hardware(),
        "software": {
            "python": platform.python_version(),
            "relay": __version__,
            "duckdb": duckdb.__version__,
            "pyarrow": pyarrow.__version__,
        },
        "dataset": {
            "name": manifest["dataset"],
            "version": manifest["dataset_version"],
            "source_parquet_files": len(manifest["files"]),
            "source_parquet_bytes": manifest["source_bytes"],
            "generation_artifact_bytes": sum(
                (generation_path / p).stat().st_size for p in manifest["artifacts"]
            ),
            "generation": manifest["generation"],
            "fingerprint": manifest["fingerprint"],
            "source_archive_sha256": manifest["archive_sha256"],
        },
        "workload": {
            "shift": SHIFT,
            "variant": "raw",
            "runs_per_configuration": runs,
            "seek_samples_per_direction_per_run": seek_samples,
            "frames_per_run": 200,
            "seek_strategy": "best_already_computed_prefix_at_or_before_target; both_directions",
            "checkpoint_intervals": [0, 128],
        },
        "methodology": {
            "clock": "time.perf_counter_ns; wall time",
            "initialization": "includes one full generation hash verification, connection and shift buffer construction per session",
            "sequential_dispatch": "reset-to-horizon reduction with frame construction; excludes initialization",
            "seek": "same deterministic real low/high timestamp targets for both configurations; checkpoints warmed by a prior admitted end seek; timings include returned frame",
            "timeline": "every distinct recorded timestamp batch, generating a frame per batch",
            "memory": "separate fresh interpreter per configuration; resource process high-water RSS and tracemalloc Python allocations; tracing excluded from latency runs",
            "cache": "OS caches not flushed; buffers/session-local checkpoints are process warm; no OS-cache-cold claim",
            "tails": "empirical p95 only with >=100 observations, not a confidence bound or SLO; samples are correlated repeated local workloads",
            "limits": "one shift on one host, host background load uncontrolled; no fleet scalability claim",
        },
        "configurations": configs,
        "measured_backward_seek_median_speedup": speedup,
        "decision": "128-event session-local checkpoints are the measured default; interval 0 disables them, trading lower memory for additional seek work",
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--memory", action="store_true")
    p.add_argument("--store", type=Path, required=True)
    p.add_argument("--interval", type=int, default=0)
    a = p.parse_args()
    print(json.dumps(memory_probe(a.store, a.interval)))
