# ADR 003: temporal availability and evidence semantics

Status: implemented.

`HistoricalEngine(store, cutoff)` opens only `observations.duckdb`. It offers parameterised event, operation-history, robot-observation and expanded-diagnostic queries; there is no public raw-SQL, snapshot, job, dependency or QA-label query method. Evidence resolution has the same historical table whitelist and independently checks source observation time. The owner of local database/Parquet files can deliberately query them outside this API; this boundary prevents accidental leakage, not hostile local file access.

`SnapshotEngine` is explicitly retrospective. Job and operation DTOs identify final-snapshot semantics. This interface supplies associated jobs and dependency graphs, including cross-job edges, without claiming that the associations or dependency revisions were observed at a historical cutoff. Its investigation methods join snapshot context to eligible observation evidence and label this mixed retrospective scope. QA values are not loaded into either database and are rejected by both evidence resolvers.

Every historical cutoff is timezone-aware, normalized to UTC and inclusive (`created_at <= cutoff`). Equivalent offsets agree; naive and finer-than-microsecond cutoff strings are rejected rather than silently rounded. Source `created_at` has microsecond resolution. Robot-clock goal timestamps are kept as exact integer epoch nanoseconds, since a timezone-aware SQL timestamp would lose their finer precision. Embedded lifecycle/goal timestamps are values, not independent availability clocks. Scheduled future timestamp values in an eligible observation are not automatically forbidden.

Within a shift, ties use observation time followed by original Parquet file and zero-based row order; diagnostic ties add the source status-array index. This is deterministic source order, not a claim of physical causal order. No state is carried across shifts and no telemetry is interpolated.

Typed `Datum` values distinguish:

| Status | Meaning |
|---|---|
| observed | A value is explicitly reported in the eligible source evidence |
| missing | The admitted source row contains a null/unreported value |
| unavailable | This interface/time has no admissible source stream or record for the field |
| not_applicable | The documented record type does not use the field, such as a dispatcher-wide operation ID or a charging-job due date |
| unknown | Eligible evidence exists, but does not establish the requested outcome/state |

Operation history exposes the last explicit reported state and the outcome only from an eligible terminal event. Without a terminal event the outcome stays unknown, even when a retrospective snapshot says SUCCESS. Current physical state remains unknown because a dispatch log does not continuously observe physical state. Both known missing terminal cases are preserved unchanged. Earlier cutoffs with no eligible events return unavailable rather than revealing whether a future operation exists.

Evidence references preserve dataset/version, shift, source table/ID, exact Parquet SHA-256, zero-based row, transformation version and optional JSON-array fragment. A resolver verifies file identity, source ID/row agreement, fragment and historical cutoff before returning the original Parquet record. Investigations carry the executed SQL hash and source references; derived values do not replace original evidence.

Cleaned-telemetry qualification from the Phase 02 targeted review: cleaned rows form an upstream retrospectively curated subset. Their membership is not proven available to a live operator at each observation time. A cleaned-data cutoff query is retrospective replay of that selected subset, not an exact reconstruction of the live operator information set. Raw data is also an archived/postprocessed recording. See [closeout decisions](../PHASE02_CLOSEOUT.md).
