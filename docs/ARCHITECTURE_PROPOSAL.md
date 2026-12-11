# Architecture proposal grounded in the Phase 01 audit

Status: proposal only. No application service, frontend or live integration is implemented.

RELAY should begin as an offline evidence explorer for a single recorded AMR campaign. The actual archive fits local analysis; batch processing and embedded SQL are sufficient. The source campaign used Kafka, Node-RED and MariaDB, but replaying a small archival dataset does not require reproducing that infrastructure.

```mermaid
flowchart LR
    A[Locked KTH archive and hashes] --> B[Immutable Parquet source layer]
    B --> C[Schema and quality validation]
    C --> D[Normalised analytical views]
    D --> E[Event-time replay with unknown states]
    E --> F[Deterministic incident rules]
    F --> G[Evidence records and human annotations]
    D --> H[Reproducible reports and figures]
    Q[QA evaluation labels] --> I[Isolated offline evaluation]
    G --> I
```

## Source and analytical layers

Keep an immutable source namespace keyed by `dataset_id`, release, archive hash, file hash, shift and table. Raw/cleaned robot tables are variants of the same observations. Use `(dataset_version, shift, entity_type, source_id)` in analytical joins and evidence identifiers. The kit catalogue is shared; a kit identifier is not a unique row. Independent datasets such as CODECO receive separate namespaces, schemas, clocks, quality rules and metrics.

Normalise JSON into typed views without rewriting source records: job payload and ordered operation membership; operation dependencies including dependency creation time; dispatch changes and metadata; robot diagnostics expanded with observation ID, subsystem, level, message and key/value fields. Link events to jobs through operations. Keep numeric telemetry units as source units until documentation or controller specification establishes them. Preserve the raw timestamp resolution and original nullable fields.

Use Parquet plus DuckDB as a proposed query layer. Current Phase 01 scripts use pandas/PyArrow and do not require DuckDB. If annotations later require transactions, start with SQLite; use PostgreSQL only if concurrency or deployment requirements justify it. Every derived row should carry transformation version, input file hash and source row key. Thresholds and mappings belong in version-controlled configuration. Pipeline steps should be rerunnable without mutating the source.

## Temporal contract

Keep record observation/storage time (`created_at`) separate from embedded controller time in event changes and robot-clock `next_goal_timestamp`. Use observed record time for availability. Embedded timestamp precision is not a guarantee of clock accuracy. At equal event timestamps, preserve source row order as a reproducible tie-break and mark transitions whose order remains ambiguous; UUID lexical order is not a proven causal order.

For historical queries, admit only source records observed by the requested timezone-aware cutoff, inclusively. Final job and operation `state`, `outcome`, `termination_reason`, `retry_count`, `start_time` and `finish_time` must not be exposed as creation-time predictors. Later state must be reconstructed from eligible events and source semantics, with explicit unknowns for gaps. Final job-operation membership and dependency revisions require their own availability checks; the Phase 01 feature projection excludes both. A scheduled due date in the future can be known already; do not discard it merely because its value exceeds the cutoff.

The QA reference time is fixed at `2026-07-31T23:00:00Z`; do not interpret “now” using the system clock. Keep gold, trap and expected-response fields outside operational queries, model prompts and feature stores. Two missing terminal dispatch events mean a replay cannot silently reach all final snapshot states. Derived state and final retrospective truth must remain distinguishable.

## Evidence and incident representation

An incident record should contain category, first/last observed timestamps, affected operation/job keys, source observation/event IDs, rule version, evidence snippets, confidence/uncertainty and annotation provenance. Preserve reported reason text. A sparse consecutive run of a stuck reason provides an observed span; it is not a continuously verified physical blockage duration. Do not carry state across shifts or arbitrarily fill long gaps.

Initial rules should extract explicit timeout events, obstruction reports, dispatcher control events and non-Ok diagnostic status changes. Lateness is a retrospective calculation against generated due dates. Group diagnostic messages with an explicit gap policy and avoid counting both parent subsystem summaries and leaf diagnostics as independent faults. Evaluate rule extraction separately from causal diagnosis or failure prediction.

## Reliability and implementation sequence after approval

1. Validate ingestion idempotency and reject checksum/schema drift; preserve exact source inventories and structured error reports.
2. Implement a small typed query/replay library, with inclusive cutoff boundaries, stable ties, explicit unknowns and evidence provenance tests.
3. Specify deterministic rules and independently adjudicated cases before computing any scores.
4. Add an incident annotation store and a narrow read-only API only when those use cases are approved.
5. Design a user interface only after evidence and replay behaviour are reviewable.

Track ingestion failures, query failures, invalid records and rule execution counts as software observability metrics in a later implementation. Do not label them physical robot reliability metrics. A production deployment would need authentication, access control, migrations, backups, monitoring and operational requirements; those are future design work. An LLM is not required for ingestion, analysis, rules, evaluation or evidence selection.

## Rejected assumptions

No fabricated fleets, synthetic industrial performance figures, commercial warehouse claims, predictive maintenance labels, online safety controller, autonomous remediation, LLM-generated incident ground truth or merged CODECO/MoRoOp history. The proposed stack is intentionally small because the verified evidence is a local archive of a laboratory campaign.
