# Phase 02 review handoff

Status: implementation complete; stop at [Phase 02 review gate #14](https://github.com/hajarmrifag/relay/issues/14). Phase 01 gate #5 was closed with the owner's explicit approval. This phase implements a data engine and investigation interfaces, not a frontend, chatbot, predictive model or live robot controller.

## Delivered foundation

- Installable, statically checked `relay` source package with separate contracts, storage, ingestion, models, database, query, evidence, CLI, serialization and benchmark modules.
- Versioned DuckDB initialization, immutable source-backed generations, atomic pointer publication and verified idempotent reuse.
- Separate historical observations and retrospective snapshots, explicit raw/cleaned selection, and no QA-label database/interface.
- Typed, timezone-aware inclusive-cutoff queries; exact Parquet evidence references and original-row resolution; retrospective jobs and dependency graphs, including cross-job dependencies.
- Four reproducible SQL investigations and actual software performance samples with raw timings and documented cache methodology.
- ADRs, CLI/API documentation, package-wheel smoke validation and automated CI.

## Measured verification

Local suite: **52 tests**, 0 failures, 0 errors, 0 skipped, recorded by pytest in `reports/phase02/tests.xml` and `test_output.txt`. This includes the unchanged Phase 01 tests and the new real-data/controlled-failure engine tests. Static typing and lint/format checks pass. Controlled corruption, SIGKILL and fsync failures are labelled software tests and do not contribute to operational findings.

The original Phase 01 reports/figures/dictionary/audit remain reproducible. Original source hashes, schemas and counts are reused rather than re-estimated. The new engine retains the same 1,382 jobs, 4,815 operations, 19,352 events, 140,386 raw and 137,427 cleaned observations. Expanded diagnostic entries total 2,391,072 raw and 2,340,883 cleaned; these overlapping variants are never added as independent incidents.

SQL investigations reproduce 8 timeout operations, 39 denied-start events, 70 selected leaf diagnostic reports and 2 missing terminal events. See [SQL_INVESTIGATIONS.md](SQL_INVESTIGATIONS.md). Median measured new-generation ingestion is 2.569 seconds and verified reuse is 88.436 ms on the recorded host. See [BENCHMARKS.md](BENCHMARKS.md) for all samples and limitations.

## Decisions and review limits

The primary source remains the verified KTH MoRoOp 1.1.0 archive, CC BY 4.0, for one physical laboratory AMR with generated workloads. CODECO integration is deferred. Historical queries admit only observations/events known by cutoff, not final job/operation snapshots or QA labels. Job links and dependencies without a historical observation stream are unavailable historically and are exposed only as retrospective context.

The two absent terminal events remain absent. The API separates last reported lifecycle state from unknown current physical state and unknown terminal outcome. Times inside JSON/robot clocks are preserved, not treated as independent arrival clocks. No root cause, continuous obstruction duration, network-outage duration or predictive failure result is inferred.

Atomicity is local POSIX-filesystem atomic publication, not distributed coordination. Physical power loss is not experimentally tested. Post-pointer fsync failure reports uncertain durability; it does not falsely promise rollback. Generation hashing on reader creation has a measurable cost, and old generations consume disk until deliberately removed after readers close. Query/evidence interface separation is not a security sandbox against the local file owner. All source-contract changes require review.

Benchmark cold samples are process-cold, not OS-cache-cold. Small campaign, few repetitions and uncontrolled host background load limit performance generalisation. Current interfaces are synchronous and use one connection per reader; sharing a reader across threads is not a promised contract. This release has no HTTP service, annotation store or automatic remediation.

Review should approve the availability/status vocabulary, snapshot/historical separation, evidence contract, atomic-publication behaviour, benchmark interpretation and minimal next scope before any Phase 03 work. CI and the pull request are linked from the [repository](https://github.com/hajarmrifag/relay) and review-gate issue. The gate remains open for human review.

## Pull request and work history

[Draft PR #15](https://github.com/hajarmrifag/relay/pull/15) targets main from `codex/phase02-operational-engine`. Implementation issues #6, #7, #8, #11, #12 and #13 are linked for closure on merge; they remain open during review. Gate #14 remains open. Source clarification and CODECO issues #9 and #10 are explicitly deferred. See `provenance/phase02_delivery.json`.

The incremental implementation commits are `c8c77a8` (verified atomic ingestion), `93cfd87` (typed queries and SQL evidence), `0f4d7d4` (failure/temporal/provenance tests), `541d295` (actual performance measurements and CI), and `b8be88b` (engine documentation and review). The final handoff commit fixes reader cutoff immutability and records the final measured artifacts. Use `git log main..HEAD --oneline --reverse` for the complete current branch history; previous history is unchanged.
