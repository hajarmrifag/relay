# Reproducible SQL investigations

Run `make engine-ingest engine-investigate`. The [reviewed SQL files](../src/relay/sql/investigations/) execute through a parameterised, explicit retrospective interface; their executed SQL hashes and exact source references are in [investigations.json](../reports/phase02/investigations.json).

These results use the full-campaign observation cutoff **2026-08-01T00:10:00+00:00**, inclusive, and the **cleaned** diagnostic variant. This differs from the QA reference cutoff `2026-07-31T23:00:00Z`; use that earlier cutoff only for queries intended to reflect the QA reference time. Snapshots remain retrospective even when an earlier observation cutoff is supplied.

## Recorded timeouts

The query retrieves 8 actual operation_failed events linked to operation snapshots with outcome FAILURE and reason TIMEOUT, plus parent-job evidence. Snapshot elapsed time is final finish minus final start, not a historically available feature or a measured obstruction duration.

| Operation | Shift | Snapshot elapsed s | Failure observed UTC |
| --- | --- | --- | --- |
| 26515ac5-cdb6-4001-aca2-5ecc89466bdf | 2026_07_27_evening | 300.1 | 2026-07-27T19:08:26.300000+00:00 |
| 3e9c170b-7920-4afa-aa47-d5b0b1ac3026 | 2026_07_29_evening | 300.04 | 2026-07-29T17:22:32.200000+00:00 |
| 47e448e9-3a5e-4096-baaf-fd5148f59409 | 2026_07_30_morning | 300.2 | 2026-07-30T06:07:04.990000+00:00 |
| f3e63001-ca44-4669-a601-4468aa59b2fb | 2026_07_30_morning | 300.12 | 2026-07-30T06:21:10.990000+00:00 |
| 9d1d6baf-426e-4150-9497-b2c86dfb9c42 | 2026_07_31_morning | 300.15 | 2026-07-31T10:06:00.520000+00:00 |
| 05645a41-e504-4aad-82c9-103e064c9a77 | 2026_07_31_morning | 300.04 | 2026-07-31T12:18:24.690000+00:00 |
| a0d6009d-6aea-4d3d-9f73-641f28711fdc | 2026_07_31_morning | 300.12 | 2026-07-31T12:23:25.520000+00:00 |
| 13ee6aa0-8bdb-41b1-bb06-6fb2a464bb80 | 2026_07_31_evening | 300.07 | 2026-07-31T17:48:52.650000+00:00 |

## Denied starts and distinct retry counters

The query retrieves 39 operation_start_denied records. The event metadata's reported start-request retry counter has this observed distribution:

| Reported start-request retry_count | Denied-start records |
| --- | --- |
| 1 | 30 |
| 2 | 3 |
| 3 | 2 |
| 4 | 2 |
| 5 | 2 |

These counters are faithfully preserved as `reported_start_request_retry_count`, alongside reported maximum retries and configured cooldown. They are not the same as the operation snapshot's `retry_count`, which is zero for every operation in the reviewed release. A denied request is not an execution restart, and configured cooldown is not an independently measured recovery duration. No unrecorded request/attempt/recovery history is inserted.

## Representative diagnostic reports

The selected leaf conditions produce 70 recorded diagnostic entries:

| Diagnostic name | Recorded entries |
| --- | --- |
| /Navigation/Robot Stuck | 43 |
| /Network/MQTT client | 1 |
| /System/Clock | 26 |

The MQTT example is cleaned observation 16716 at 2026-07-27T16:36:52.500Z. It reports Disconnected; it does not establish an outage interval. Clock reports do not provide a calibrated offset. Obstruction diagnostics are a different channel from stuck_reason; their counts are not expected to equal the 207 obstruction observations found in Phase 01. Parent/leaf diagnostic reports may describe the same underlying condition and are not independent physical faults.

## Missing terminal events

At the full-campaign horizon the query identifies 2 operations with a start event and no terminal event:

| Operation | Shift | Retrospective outcome | Historical terminal outcome |
| --- | --- | --- | --- |
| 5cb16259-896d-4bac-93b0-ea40080f5ef8 | 2026_07_29_morning | SUCCESS | unknown: no terminal event observed by cutoff |
| 58eb0306-e0ba-433e-82ae-7a67d0981979 | 2026_07_30_morning | SUCCESS | unknown: no terminal event observed by cutoff |

Historical operation queries return last reported state RUNNING and unknown terminal outcome for these records. This does not assert that the physical AMR is still running or that charging failed. At earlier cutoffs this SQL can also return genuinely unfinished operations; its full-horizon count is not a cutoff-independent data defect count. No synthetic completion, retry or failure event is generated.

Every finding has one or more EvidenceRef values. `SnapshotEngine.evidence.resolve(ref)` returns the corresponding original source row. Historical evidence resolution additionally enforces its cutoff and rejects snapshot/QA sources. Claims above concern recorded reports and exact arithmetic only; no fault classification, root cause, continuous duration, predictive model or benchmark accuracy is asserted.
