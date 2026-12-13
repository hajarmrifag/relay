# RELAY

**Robotics Operations Intelligence and Incident Response**

A robotics operations investigation platform built around traceable evidence, explicit uncertainty and reproducible engineering. Phase 02 delivers the typed operational data engine: verified Parquet ingestion, versioned DuckDB analysis, historical observation queries and source-linked retrospective investigations.

The source is **one physical wheel.me AMR in a KTH laboratory**, executing **experimentally generated jobs, deadlines and station waiting times**. It is not commercial Geek+ warehouse data or a fleet deployment. No frontend, chatbot, predictive failure model or live robot controller is implemented.

## Phase 02 capabilities

- Atomic publication of immutable DuckDB generations, with archive/file checksums, schema/count/reference validation, idempotent reuse, writer locking and interrupted-ingestion recovery.
- Physically separate observations and retrospective snapshots. Historical queries cannot access final snapshot fields, job/dependency associations with unproven historical availability, or QA labels.
- Typed jobs, operations, events, dependencies, robot observations and expanded diagnostics, preserving dataset/version, source hashes/IDs/rows, shifts and transformation identity.
- Parameterised UTC queries with explicit timezone-aware inclusive cutoffs, deterministic source-row ordering and mandatory raw/cleaned selection.
- Reusable Python query and evidence interfaces, a documented JSON CLI, reproducible SQL investigations and actual software performance measurements.

[Engine architecture, CLI and API documentation](docs/ENGINE.md) · [Architecture decisions](docs/adr/) · [Phase 02 review handoff](docs/PHASE02_REVIEW.md)

Phase 01 was approved in [gate #5](https://github.com/hajarmrifag/relay/issues/5). Phase 02 stops at [review gate #14](https://github.com/hajarmrifag/relay/issues/14). Review work is on `codex/phase02-operational-engine`; main retains Phase 01 until the pull request is reviewed and merged.

## Reproduce the engine

Python **3.14**, Git and a local macOS/Linux filesystem are required. From the review branch:

```bash
git clone --branch codex/phase02-operational-engine https://github.com/hajarmrifag/relay.git
cd relay
make setup
make download
make engine-ingest
make engine-investigate
make test
make lint typecheck build
```

Source data and analytical generations remain under ignored `.local/`. The downloader uses the approved KTH archive and requires no dataset token. Ingestion requires that archive and its exact verified Parquet extraction; it does not fetch a moving release or manufacture replacement data.

```bash
# Unknown terminal outcome remains unknown despite a successful final snapshot.
.venv/bin/relay history --shift 2026_07_29_morning \
  --operation 5cb16259-896d-4bac-93b0-ea40080f5ef8 \
  --cutoff 2026-08-01T00:10:00Z

# Retrieve an actual reported diagnostic condition with original-record evidence.
.venv/bin/relay diagnostics --shift 2026_07_27_evening --variant cleaned \
  --name '/Network/MQTT client' --level Error --cutoff 2026-07-31T23:00:00Z
```

The CLI emits JSON results and structured stderr logs/errors. Historical cutoffs are inclusive and must include a timezone. Original nanosecond robot-clock values are retained exactly. Future values inside already observed records are distinct from future record availability. Raw and cleaned observations are overlapping variants, not independent data to add together.

## Measured operational evidence

All 47 Parquet files are pinned to **MoRoOp 1.1.0** and individually hashed.

| Source evidence | Actual count |
|---|---:|
| Jobs / operations | 1,382 / 4,815 |
| Dispatch events | 19,352 |
| Raw / cleaned robot observations | 140,386 / 137,427 |
| Failed jobs / operations | 8 / 8 |
| Obstruction observations preserved in cleaned data | 207 |
| Successful operation snapshots missing terminal dispatch events | 2 |
| Dependency edges / cross-job edges | 3,488 / 55 |

The Phase 02 SQL investigations reproduce **8 timeout operations**, **39 denied-start events**, and **70 selected leaf diagnostic reports**. Denied-start metadata contains request-retry counters; these are preserved separately from final operation retry counts, which are all zero. No execution retry/recovery history is invented.

Historical queries expose last reported state and an unknown terminal outcome for the two missing-event cases. They do not fabricate completion transitions or assert that a robot remained physically running. Snapshot context is explicitly retrospective. The MQTT disconnect example supports a report at one observation, not a network-outage interval.

[SQL investigations and evidence](docs/SQL_INVESTIGATIONS.md) · [Generated findings](reports/phase02/investigations.json)

## Actual software measurements and verification

On the recorded **Apple M5, 16 GiB** host, three end-to-end ingestion runs measured a median **2.569 seconds**; verified idempotent reuse measured **88.436 ms**. New-process and warm-connection queries were measured separately, with every sample retained. OS caches were not flushed or controlled. These are software timings for this small archive, not industrial robotics performance or scalability claims.

[Hardware, methodology and complete timing results](docs/BENCHMARKS.md) · [Raw benchmark samples](reports/phase02/benchmark.json)

The local combined suite passed **52 tests**, including original Phase 01 checks and real-data engine tests for idempotency, SIGKILL recovery, controlled publication failure, corruption/schema drift, references, cross-job edges, timestamp ties, inclusive boundaries/timezones, future-state protection, missing terminal events, evidence provenance and raw/cleaned/QA isolation. Artificial mutations appear exclusively in labelled software failure tests. Static typing, lint, formatting and wheel smoke checks pass. See [recorded test output](reports/phase02/test_output.txt) and [actual CI status](https://github.com/hajarmrifag/relay/actions).

```bash
make reproduce                 # Preserve the original Phase 01 analysis and figures
make verify-reproducibility    # Exact hashes for 29 original measured artifacts
make benchmark                 # Rerun real software timings; values will vary
```

## Evidence and review limits

Final snapshots are not event histories. Missing events, unavailable associations and unknown outcomes remain explicit. Sparse observations do not establish continuous obstruction/outage duration or root cause. The dataset lacks independent physical fault ground truth and sufficient failures for predictive modelling. CODECO remains deferred and separate.

Atomic publication targets a local POSIX filesystem. Distributed coordination, physical power-loss guarantees, a production HTTP service and automatic old-generation cleanup are outside this phase. A post-pointer fsync failure reports uncertain durability, not a false rollback. API separation protects against accidental temporal leakage; it is not a sandbox against the local file owner.

## Preserved Phase 01 evidence

- [Sources, licences and provenance](DATA_SOURCES.md)
- [Every-field source dictionary](DATA_DICTIONARY.md)
- [Frozen Phase 01 audit and original findings](docs/DATA_AUDIT.md)
- [Original scope and detectability matrix](docs/PROJECT_SCOPE.md)
- [Original architecture proposal](docs/ARCHITECTURE_PROPOSAL.md)
- [Approved Phase 01 review record](docs/PHASE01_REVIEW.md)
- [GitHub milestones and backlog](docs/BACKLOG.md)

The original audit reflects Phase 01 as delivered; subsequent approval and implementation are recorded in the review gates and ADRs. Deterministic analysis and SQL compute the findings. No LLM substitutes for parsing, arithmetic, operational labels or evaluation.

## Attribution

Based on **MoRoOp 1.1.0**, Jan-Felix Klein and contributors, KTH Royal Institute of Technology, [version DOI](https://doi.org/10.71775/kth.sng0b-6s915), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). RELAY adds normalized analytical caches, audits, evidence selection, SQL investigations and visualisations; original source bytes are unchanged. See the [paper](https://arxiv.org/abs/2610.02428v1), [source documentation](DATA_SOURCES.md) and [file manifest](provenance/files.sha256.json). RELAY code is [MIT licensed](LICENSE); source-derived data outputs retain CC BY 4.0. No endorsement is implied. Software timing measurements describe RELAY's execution environment.

Cleaned-telemetry qualification from the Phase 02 targeted review: cleaned rows form an upstream retrospectively curated subset. Their membership is not proven available to a live operator at each observation time. A cleaned-data cutoff query is retrospective replay of that selected subset, not an exact reconstruction of the live operator information set. Raw data is also an archived/postprocessed recording. See [closeout decisions](docs/PHASE02_CLOSEOUT.md).
