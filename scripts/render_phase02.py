"""Render Phase 02 measured reports from actual benchmark, SQL and test outputs."""

import json
import statistics
import xml.etree.ElementTree as ET
from pathlib import Path


def table(headers, rows):
    return (
        "| "
        + " | ".join(headers)
        + " |\n| "
        + " | ".join(["---"] * len(headers))
        + " |\n"
        + "".join(
            "| " + " | ".join(str(v).replace("|", "\\|") for v in row) + " |\n" for row in rows
        )
    )


if __name__ == "__main__":
    benchmark = json.loads(Path("reports/phase02/benchmark.json").read_text())
    investigations = json.loads(Path("reports/phase02/investigations.json").read_text())
    tests = ET.parse("reports/phase02/tests.xml").getroot().find("testsuite")
    results = {r["name"]: r for r in investigations["results"]}
    summary = {name: len(r["rows"]) for name, r in results.items()}
    rows = []
    for name, q in benchmark["queries"].items():
        rows.append(
            (
                name,
                q["result_count"],
                f"{statistics.median(r['open_and_integrity_ms'] for r in q['process_cold']):.3f}",
                f"{statistics.median(r['query_and_dto_ms'] for r in q['process_cold']):.3f}",
                f"{q['warm_query']['median_ms']:.3f}",
                f"{q['warm_query']['min_ms']:.3f}–{q['warm_query']['max_ms']:.3f}",
            )
        )
    b = benchmark
    hw = b["hardware"]
    text = f"""# Actual Phase 02 software performance measurements

Measured at {b["measured_at_utc"]}. These are local software timings, not robot reliability, physical-operation benchmarks or predictions. The complete raw samples and methodology are in [benchmark.json](../reports/phase02/benchmark.json). Timing values are observations of one host and are expected to vary on rerun.

## Environment and inputs

- Hardware: {hw["cpu"]}, {hw["physical_cpus"]} physical / {hw["logical_cpus"]} logical CPUs, {hw["physical_memory_bytes"]} bytes physical memory; {hw["machine"]}; {hw["platform"]}.
- Software: Python {b["software"]["python"]}, DuckDB {b["software"]["duckdb"]}, PyArrow {b["software"]["pyarrow"]}, RELAY {b["software"]["relay"]}. Full environment is pinned in `requirements-engine.lock.txt`; original Phase 01 pins remain unchanged.
- DuckDB execution threads: {b["method"]["threads"]}.
- Source: {b["input"]["parquet_files"]} verified Parquet files, {b["input"]["parquet_bytes"]:,} bytes; archive {b["input"]["archive_bytes"]:,} bytes. SHA-256 `{b["input"]["archive_sha256"]}`.
- Observations database: {b["output"]["database_bytes"]["observations"]:,} bytes; snapshots database: {b["output"]["database_bytes"]["snapshots"]:,} bytes. The generation additionally retains exact Parquet source bytes for evidence resolution.
- Peak benchmark-process RSS: {b["output"]["peak_process_rss_bytes"]:,} bytes, an observed process high-water mark across the run, not an isolated per-query measurement.
- Source/transform fingerprint: `{b["input"]["fingerprint"]}`.

## Ingestion and verified reuse

{table(["Workload", "Runs", "Minimum ms", "Median ms", "Maximum ms"], [(label, b[key]["runs"], f"{b[key]['min_ms']:.3f}", f"{b[key]['median_ms']:.3f}", f"{b[key]['max_ms']:.3f}") for label, key in [("New immutable generation", "ingestion"), ("Verified idempotent reuse", "verified_idempotent_reuse")]])}
New-generation timings include archive/file verification, copied-byte re-verification, typed loading, diagnostic expansion, referential and dependency validation, transactions, artifact hashing and fsync publication. Reuse still verifies original sources and all published artifact hashes; it does not append rows or bypass integrity checks.

## Representative queries

All values below are measured milliseconds. A cold sample uses a new Python interpreter and DuckDB connection. Open/integrity time includes generation hash verification and database opening; query/DTO time starts afterward. The raw report also includes parent-observed whole-process wall time, including interpreter startup. Warm measurements use one connection with one untimed warm-up followed by {next(iter(b["queries"].values()))["warm_query"]["runs"]} measured repetitions. Each cold query has {len(next(iter(b["queries"].values()))["process_cold"])} samples.

{table(["Query", "Result count", "Process-cold open median ms", "Process-cold query median ms", "Warm query median ms", "Warm min–max ms"], rows)}

The operation-history workload uses the real missing-terminal operation `5cb16259-896d-4bac-93b0-ea40080f5ef8` in `2026_07_29_morning`. Diagnostic lookup retrieves the cleaned MQTT Error report from `2026_07_27_evening`. The dependency workload retrieves ancestors of timeout operation `26515ac5-cdb6-4001-aca2-5ecc89466bdf`. SQL workloads extract recorded timeout and denied-start evidence. Result counts are checked for agreement across every measured repetition.

**These are not OS-cache-cold measurements.** OS caches are not flushed; source and artifact verification necessarily reads files. New interpreters reset process/connection state, not the operating system cache. Host background load, thermal state and disk-cache residency are not controlled. Repetitions are small and support inspection of this local campaign, not general scalability claims or a performance service-level objective.

Reproduce from the repository root with `make benchmark`, or `relay benchmark --store .local/benchmark-engine --runs 3 --warm-runs 7 --output reports/phase02/benchmark.json`. Benchmark stores retain old generations; choose a disposable store or explicitly manage disk usage after readers have closed. CI runs a separate benchmark smoke check and does not treat host-specific timings as golden values.
"""
    Path("docs/BENCHMARKS.md").write_text(text)
    denied = results["denied_starts"]["rows"]
    retry = {}
    for row in denied:
        v = row["values"]["reported_start_request_retry_count"]
        retry[v] = retry.get(v, 0) + 1
    diag = {}
    for row in results["diagnostic_conditions"]["rows"]:
        name = row["values"]["name"]
        diag[name] = diag.get(name, 0) + 1
    timeout_table = table(
        ["Operation", "Shift", "Snapshot elapsed s", "Failure observed UTC"],
        [
            (
                r["values"]["operation_id"],
                r["values"]["shift"],
                r["values"]["snapshot_elapsed_seconds"],
                r["values"]["failure_observed_at"],
            )
            for r in results["timeouts"]["rows"]
        ],
    )
    text = f"""# Reproducible SQL investigations

Run `make engine-ingest engine-investigate`. The [reviewed SQL files](../src/relay/sql/investigations/) execute through a parameterised, explicit retrospective interface; their executed SQL hashes and exact source references are in [investigations.json](../reports/phase02/investigations.json).

These results use the full-campaign observation cutoff **{investigations["cutoff"]}**, inclusive, and the **{investigations["variant"]}** diagnostic variant. This differs from the QA reference cutoff `2026-07-31T23:00:00Z`; use that earlier cutoff only for queries intended to reflect the QA reference time. Snapshots remain retrospective even when an earlier observation cutoff is supplied.

## Recorded timeouts

The query retrieves {summary["timeouts"]} actual operation_failed events linked to operation snapshots with outcome FAILURE and reason TIMEOUT, plus parent-job evidence. Snapshot elapsed time is final finish minus final start, not a historically available feature or a measured obstruction duration.

{timeout_table}
## Denied starts and distinct retry counters

The query retrieves {summary["denied_starts"]} operation_start_denied records. The event metadata's reported start-request retry counter has this observed distribution:

{table(["Reported start-request retry_count", "Denied-start records"], sorted(retry.items()))}
These counters are faithfully preserved as `reported_start_request_retry_count`, alongside reported maximum retries and configured cooldown. They are not the same as the operation snapshot's `retry_count`, which is zero for every operation in the reviewed release. A denied request is not an execution restart, and configured cooldown is not an independently measured recovery duration. No unrecorded request/attempt/recovery history is inserted.

## Representative diagnostic reports

The selected leaf conditions produce {summary["diagnostic_conditions"]} recorded diagnostic entries:

{table(["Diagnostic name", "Recorded entries"], sorted(diag.items()))}
The MQTT example is cleaned observation 16716 at 2026-07-27T16:36:52.500Z. It reports Disconnected; it does not establish an outage interval. Clock reports do not provide a calibrated offset. Obstruction diagnostics are a different channel from stuck_reason; their counts are not expected to equal the 207 obstruction observations found in Phase 01. Parent/leaf diagnostic reports may describe the same underlying condition and are not independent physical faults.

## Missing terminal events

At the full-campaign horizon the query identifies {summary["missing_terminals"]} operations with a start event and no terminal event:

{table(["Operation", "Shift", "Retrospective outcome", "Historical terminal outcome"], [(r["values"]["operation_id"], r["values"]["shift"], r["values"]["final_snapshot_outcome"], r["values"]["historical_terminal_outcome"]) for r in results["missing_terminals"]["rows"]])}
Historical operation queries return last reported state RUNNING and unknown terminal outcome for these records. This does not assert that the physical AMR is still running or that charging failed. At earlier cutoffs this SQL can also return genuinely unfinished operations; its full-horizon count is not a cutoff-independent data defect count. No synthetic completion, retry or failure event is generated.

Every finding has one or more EvidenceRef values. `SnapshotEngine.evidence.resolve(ref)` returns the corresponding original source row. Historical evidence resolution additionally enforces its cutoff and rejects snapshot/QA sources. Claims above concern recorded reports and exact arithmetic only; no fault classification, root cause, continuous duration, predictive model or benchmark accuracy is asserted.
"""
    Path("docs/SQL_INVESTIGATIONS.md").write_text(text)
    review = f"""# Phase 02 review handoff

Status: implementation complete; stop at [Phase 02 review gate #14](https://github.com/hajarmrifag/relay/issues/14). Phase 01 gate #5 was closed with the owner's explicit approval. This phase implements a data engine and investigation interfaces, not a frontend, chatbot, predictive model or live robot controller.

## Delivered foundation

- Installable, statically checked `relay` source package with separate contracts, storage, ingestion, models, database, query, evidence, CLI, serialization and benchmark modules.
- Versioned DuckDB initialization, immutable source-backed generations, atomic pointer publication and verified idempotent reuse.
- Separate historical observations and retrospective snapshots, explicit raw/cleaned selection, and no QA-label database/interface.
- Typed, timezone-aware inclusive-cutoff queries; exact Parquet evidence references and original-row resolution; retrospective jobs and dependency graphs, including cross-job dependencies.
- Four reproducible SQL investigations and actual software performance samples with raw timings and documented cache methodology.
- ADRs, CLI/API documentation, package-wheel smoke validation and automated CI.

## Measured verification

Local suite: **{tests.attrib["tests"]} tests**, {tests.attrib["failures"]} failures, {tests.attrib["errors"]} errors, {tests.attrib["skipped"]} skipped, recorded by pytest in `reports/phase02/tests.xml` and `test_output.txt`. This includes the unchanged Phase 01 tests and the new real-data/controlled-failure engine tests. Static typing and lint/format checks pass. Controlled corruption, SIGKILL and fsync failures are labelled software tests and do not contribute to operational findings.

The original Phase 01 reports/figures/dictionary/audit remain reproducible. Original source hashes, schemas and counts are reused rather than re-estimated. The new engine retains the same {b["output"]["counts"]["jobs"]:,} jobs, {b["output"]["counts"]["operations"]:,} operations, {b["output"]["counts"]["dispatch_events"]:,} events, {b["output"]["counts"]["robot_state_raw"]:,} raw and {b["output"]["counts"]["robot_state_cleaned"]:,} cleaned observations. Expanded diagnostic entries total {b["output"]["counts"]["diagnostics_raw"]:,} raw and {b["output"]["counts"]["diagnostics_cleaned"]:,} cleaned; these overlapping variants are never added as independent incidents.

SQL investigations reproduce {summary["timeouts"]} timeout operations, {summary["denied_starts"]} denied-start events, {summary["diagnostic_conditions"]} selected leaf diagnostic reports and {summary["missing_terminals"]} missing terminal events. See [SQL_INVESTIGATIONS.md](SQL_INVESTIGATIONS.md). Median measured new-generation ingestion is {b["ingestion"]["median_ms"] / 1000:.3f} seconds and verified reuse is {b["verified_idempotent_reuse"]["median_ms"]:.3f} ms on the recorded host. See [BENCHMARKS.md](BENCHMARKS.md) for all samples and limitations.

## Decisions and review limits

The primary source remains the verified KTH MoRoOp 1.1.0 archive, CC BY 4.0, for one physical laboratory AMR with generated workloads. CODECO integration is deferred. Historical queries admit only observations/events known by cutoff, not final job/operation snapshots or QA labels. Job links and dependencies without a historical observation stream are unavailable historically and are exposed only as retrospective context.

The two absent terminal events remain absent. The API separates last reported lifecycle state from unknown current physical state and unknown terminal outcome. Times inside JSON/robot clocks are preserved, not treated as independent arrival clocks. No root cause, continuous obstruction duration, network-outage duration or predictive failure result is inferred.

Atomicity is local POSIX-filesystem atomic publication, not distributed coordination. Physical power loss is not experimentally tested. Post-pointer fsync failure reports uncertain durability; it does not falsely promise rollback. Generation hashing on reader creation has a measurable cost, and old generations consume disk until deliberately removed after readers close. Query/evidence interface separation is not a security sandbox against the local file owner. All source-contract changes require review.

Benchmark cold samples are process-cold, not OS-cache-cold. Small campaign, few repetitions and uncontrolled host background load limit performance generalisation. Current interfaces are synchronous and use one connection per reader; sharing a reader across threads is not a promised contract. This release has no HTTP service, annotation store or automatic remediation.

Review should approve the availability/status vocabulary, snapshot/historical separation, evidence contract, atomic-publication behaviour, benchmark interpretation and minimal next scope before any Phase 03 work. CI and the pull request are linked from the [repository](https://github.com/hajarmrifag/relay) and review-gate issue. The gate remains open for human review.
"""
    review += "\n## Pull request and work history\n\n[Draft PR #15](https://github.com/hajarmrifag/relay/pull/15) targets main from `codex/phase02-operational-engine`. Implementation issues #6, #7, #8, #11, #12 and #13 are linked for closure on merge; they remain open during review. Gate #14 remains open. Source clarification and CODECO issues #9 and #10 are explicitly deferred. See `provenance/phase02_delivery.json`.\n\nThe incremental implementation commits are `c8c77a8` (verified atomic ingestion), `93cfd87` (typed queries and SQL evidence), `0f4d7d4` (failure/temporal/provenance tests), `541d295` (actual performance measurements and CI), and `b8be88b` (engine documentation and review). The final handoff commit fixes reader cutoff immutability and records the final measured artifacts. Use `git log main..HEAD --oneline --reverse` for the complete current branch history; previous history is unchanged.\n"
    Path("docs/PHASE02_REVIEW.md").write_text(review)
    print(
        "Rendered Phase 02 benchmark, SQL investigation and review documents from actual artifacts"
    )
