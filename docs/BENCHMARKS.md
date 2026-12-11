# Actual Phase 02 software performance measurements

Measured at 2026-12-11T11:10:52.491025+00:00. These are local software timings, not robot reliability, physical-operation benchmarks or predictions. The complete raw samples and methodology are in [benchmark.json](../reports/phase02/benchmark.json). Timing values are observations of one host and are expected to vary on rerun.

## Environment and inputs

- Hardware: Apple M5, 10 physical / 10 logical CPUs, 17179869184 bytes physical memory; arm64; macOS-26.5-arm64-arm-64bit-Mach-O.
- Software: Python 3.14.7, DuckDB 2.0.1, PyArrow 26.0.1, RELAY 0.2.0. Full environment is pinned in `requirements-engine.lock.txt`; original Phase 01 pins remain unchanged.
- DuckDB execution threads: 2.
- Source: 47 verified Parquet files, 26,805,762 bytes; archive 14,897,417 bytes. SHA-256 `67aeb79377cafc5f5691af1e2e0aa617ebd632d1203b16cf8456156d045f6c1d`.
- Observations database: 97,792,000 bytes; snapshots database: 4,206,592 bytes. The generation additionally retains exact Parquet source bytes for evidence resolution.
- Peak benchmark-process RSS: 2,384,543,744 bytes, an observed process high-water mark across the run, not an isolated per-query measurement.
- Source/transform fingerprint: `c3f1c81b082ec8cdaabe2ece8f028faae0e9b0888effbfe1c4e8c1b4cd5d5999`.

## Ingestion and verified reuse

| Workload | Runs | Minimum ms | Median ms | Maximum ms |
| --- | --- | --- | --- | --- |
| New immutable generation | 3 | 2482.039 | 2568.624 | 2685.185 |
| Verified idempotent reuse | 3 | 81.841 | 88.436 | 90.239 |

New-generation timings include archive/file verification, copied-byte re-verification, typed loading, diagnostic expansion, referential and dependency validation, transactions, artifact hashing and fsync publication. Reuse still verifies original sources and all published artifact hashes; it does not append rows or bypass integrity checks.

## Representative queries

All values below are measured milliseconds. A cold sample uses a new Python interpreter and DuckDB connection. Open/integrity time includes generation hash verification and database opening; query/DTO time starts afterward. The raw report also includes parent-observed whole-process wall time, including interpreter startup. Warm measurements use one connection with one untimed warm-up followed by 7 measured repetitions. Each cold query has 3 samples.

| Query | Result count | Process-cold open median ms | Process-cold query median ms | Warm query median ms | Warm min–max ms |
| --- | --- | --- | --- | --- | --- |
| denied_starts | 39 | 60.801 | 6.395 | 1.038 | 1.005–1.214 |
| dependency_graph | 1 | 60.226 | 25.291 | 20.213 | 18.838–21.364 |
| diagnostic_lookup | 1 | 59.834 | 5.535 | 1.048 | 0.934–1.167 |
| operation_history | 3 | 61.894 | 4.638 | 0.651 | 0.612–0.814 |
| timeouts | 8 | 61.431 | 6.868 | 1.780 | 1.543–5.970 |


The operation-history workload uses the real missing-terminal operation `5cb16259-896d-4bac-93b0-ea40080f5ef8` in `2026_07_29_morning`. Diagnostic lookup retrieves the cleaned MQTT Error report from `2026_07_27_evening`. The dependency workload retrieves ancestors of timeout operation `26515ac5-cdb6-4001-aca2-5ecc89466bdf`. SQL workloads extract recorded timeout and denied-start evidence. Result counts are checked for agreement across every measured repetition.

**These are not OS-cache-cold measurements.** OS caches are not flushed; source and artifact verification necessarily reads files. New interpreters reset process/connection state, not the operating system cache. Host background load, thermal state and disk-cache residency are not controlled. Repetitions are small and support inspection of this local campaign, not general scalability claims or a performance service-level objective.

Reproduce from the repository root with `make benchmark`, or `relay benchmark --store .local/benchmark-engine --runs 3 --warm-runs 7 --output reports/phase02/benchmark.json`. Benchmark stores retain old generations; choose a disposable store or explicitly manage disk usage after readers have closed. CI runs a separate benchmark smoke check and does not treat host-specific timings as golden values.
