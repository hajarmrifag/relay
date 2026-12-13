# Phase 03 review handoff

Status: implementation complete; **stop at [review gate #22](https://github.com/hajarmrifag/relay/issues/22)**. The Phase 03 branch is `codex/phase03-historical-replay`. Do not merge or begin another phase without review. [Draft PR #23](https://github.com/hajarmrifag/relay/pull/23) contains the exact review head and CI checks.

## Phase 02 closeout

The remote head matched reviewed commit `7ab1219a29be8f215a0f53167216503ac7a9187a`; no intervening changes existed. Correction `575c8a0` hardened fragment syntax/type/bounds, distinguished unresolved intermediate histories from full-horizon reconciliation absence, and documented retrospectively curated cleaned membership. All 71 closeout tests, original reproduction, typing, lint, wheel and four CI checks passed. PR #15 was marked ready and merged with merge commit `b2b6b578eff7b56b8bfcb8e0d2b39e49f1ee35d2`. Gate #14 and the Phase 02 milestone are closed. [Machine-readable closeout](../provenance/phase02_closeout.json) and the [approval comment](https://github.com/hajarmrifag/relay/issues/14#issuecomment-7667740170) preserve the decisions. Original commits and measured artifacts remain intact.

## Delivered behavior

A typed generation-pinned session buffers one selected shift/variant, verifies integrity once, and deterministically reduces source-ordered dispatch events. Play/pause, seek, reset, virtual speed and complete tied-timestamp steps are exposed through Python and JSON/JSONL CLI adapters. Last recorded robot values include time, age, exact evidence and explicit physical-state uncertainty. Timeline filters and source evidence remain cutoff-bounded. A separate reconciliation module deliberately opens final snapshots from the same pinned generation; playback never loads snapshot/QA context.

[Replay contracts and commands](REPLAY.md), [ADR 005](adr/005-replay-knowledge-and-timestamp-batches.md), [measured optimization decision](adr/006-measured-session-buffers-and-checkpoints.md), [coordinate/unit investigation](COORDINATE_SEMANTICS.md) and [recorded examples](REPLAY_EXAMPLES.md) describe behavior and limits.

## Actual all-shift evaluation

The [real-data evaluation](../reports/phase03/evaluation.json) checks all nine shifts, all 4,815 operations and 19,352 dispatch events independently for raw and cleaned variants. It checks terminal availability one microsecond before and exactly at each observed event timestamp, complete inclusive timestamp groups, lifecycle changes and original Parquet source rows. The explicit-field oracle uses dispatch records rather than final snapshots. Agreement is not independent physical diagnostic accuracy. Both variants cover the same campaign; their counts must not be added.

| Shift | Operations | Terminal observed / snapshot agreement | Absent terminal evidence | Raw / cleaned robot observations |
|---|---:|---:|---:|---:|
| 2026_07_27_evening | 535 | 535 | 0 | 15389 / 15038 |
| 2026_07_27_morning | 536 | 536 | 0 | 15549 / 15194 |
| 2026_07_28_evening | 538 | 538 | 0 | 15566 / 15252 |
| 2026_07_28_morning | 540 | 540 | 0 | 15912 / 15553 |
| 2026_07_29_evening | 539 | 539 | 0 | 15491 / 15168 |
| 2026_07_29_morning | 541 | 540 | 1 | 15546 / 15182 |
| 2026_07_30_morning | 520 | 519 | 1 | 15053 / 14711 |
| 2026_07_31_evening | 533 | 533 | 0 | 15931 / 15694 |
| 2026_07_31_morning | 533 | 533 | 0 | 15949 / 15635 |

Terminal coverage is **4,813 / 4,815 = 99.958463%**. There are 4,813 agreeing recorded outcomes, zero recorded outcome disagreements and two end-of-recording terminal-evidence absences. The last two are unknown historical outcomes, not reconstructed SUCCESS events or physical failures:

- `2026_07_29_morning`: `5cb16259-896d-4bac-93b0-ea40080f5ef8`.
- `2026_07_30_morning`: `58eb0306-e0ba-433e-82ae-7a67d0981979`.

Both are charging operations with a last reported RUNNING lifecycle and separate SUCCESS final snapshots. Intermediate cutoffs classify absent outcomes as not yet observed or unfinished/unresolved. Even at full horizon, absence cannot establish a lost message, logging cause or completion timestamp. No reducer inconsistency notices arose in the recorded campaign; controlled software tests exercise unsupported and contradictory inputs without adding them to operational counts.

## Demonstrations and measured performance

Four reproducible traces/figures cover recorded normal success, the July 27 timeout, July 31 obstruction/timeout overlap and unknown charging terminal outcome. July 27's failure becomes observable at `2026-07-27T19:08:26.300000Z`, remaining unknown one microsecond earlier. July 31's failure becomes observable at `2026-07-31T12:23:25.520000Z`; obstruction reports in the window establish neither causation nor continuous obstruction duration. All plotted samples have original source references in JSON sidecars. See [boundary tables and figures](REPLAY_EXAMPLES.md).

The [benchmark report](REPLAY_BENCHMARKS.md) records hardware/software, dataset bytes, workload counts, raw samples, wall-clock methodology, initialization, dispatch reduction/timestamp traversal throughput, forward/backward seek, diverse frames and separate-process memory. The preserved prototype motivated forward prefix reuse; the configurable 128-event default follows measured seek benefits. Initialization has three runs per configuration, seeks 360 samples per direction and frames 600; empirical tails are limited to the latter workloads. There is no controlled OS-cache-cold claim, industrial benchmark or fleet scaling extrapolation.

## Validation and reproducibility

The full local suite passes **110 tests**; [console](../reports/phase03/test_output.txt) and [JUnit](../reports/phase03/tests.xml) retain measured results. It includes all original data/engine checks, SIGKILL recovery, corruption/schema drift, cross-job references, equal timestamps, UTC conversions, immutable inclusive ceilings, generation and checkpoint context isolation, cached seek equivalence against the zero-checkpoint baseline, forward/backward playback, all eight timeout boundaries, both missing outcomes, evidence resolution, raw/cleaned separation, QA/snapshot exclusion, resource reuse and CLI controls. Artificial records/mutations are explicitly labelled software-only and excluded from metrics/examples. All dispatcher controls, including unsupported-by-this-recording pause/resume scenarios, are tested only as software behavior.

`make lint typecheck build` passes. [Offline installed-wheel smoke](../reports/phase03/wheel_smoke.json) imports the temporary installed package, checks all six SQL resources and no dataset payloads, then replays an actual terminal boundary. [Replay reproduction](../reports/phase03/reproduction.json) compares evaluation and nine example JSON files, normalizing only ingestion identity and output paths. Original source hashes, identifiers, timestamps, values, dataset and reducer versions are compared exactly. Figures regenerate from compared observations; font/raster bytes are not portable golden outputs. The original 29 Phase 01 artifacts reproduce byte-for-byte, and original Phase 02 full-horizon SQL findings compare byte-for-byte.

CI independently downloads/verifies the pinned archive, reproduces Phase 01, checks engine/test/type/lint/wheel behavior, evaluates all replay shifts, compares traces and exercises benchmarks without timing thresholds. [PR checks and workflow runs](https://github.com/hajarmrifag/relay/actions) are the source of current CI status. Historical local benchmark results are not replaced by CI timings.

```bash
make setup download engine-ingest
make test lint typecheck build
.venv/bin/python scripts/smoke_wheel.py
make verify-phase03 verify-phase02 verify-reproducibility
make replay-examples replay-evaluate replay-benchmark
```

## Limits and decisions for review

- Raw and cleaned remain explicit overlapping variants; cleaned membership is retrospective, and even raw is archived/postprocessed rather than complete live ingress. Replay reconstructs admitted recorded knowledge, not an exact live operator information set.
- Observation-time ordering and embedded controller times are distinct; deterministic source order does not establish cross-source causal order, clock calibration or network latency.
- Last samples have age, not continuous validity. Physical state remains unknown. No route interpolation, synthetic floor plan, inferred angular units, obstruction/outage duration or root-cause conclusion is produced.
- Snapshot agreement has no independent physical ground truth. Sparse failures cannot support predictive modelling or diagnostic-accuracy claims. Request retry counters do not imply execution retries.
- Benchmarks cover one shift on one local host, with uncontrolled background load and unflushed OS caches; one fresh-process RSS probe per configuration is not an isolated causal memory estimate.
- Session buffers/checkpoints are private local analysis state, not a security sandbox. Already issued bounded evidence resolvers retain their own cutoffs. No shared/persisted checkpoint cache exists.
- Upstream lifecycle clarification remains issue #9, CODECO remains separate/deferred issue #10. Neither blocks the defined recorded-replay scope. There is no frontend, chatbot, predictive model, live controller, automatic remediation or infrastructure expansion.

Review should assess the knowledge boundary, timestamp-batch semantics, separate reconciliation, checkpoint correctness, measured tradeoffs and CLI evidence before authorizing another phase. Gate #22 remains open; Phase 03 is not approved or merged by this implementation handoff.
