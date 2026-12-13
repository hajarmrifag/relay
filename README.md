# RELAY

**Robotics Operations Intelligence and Incident Response**

An evidence-backed robotics operations investigation platform. Phase 03 adds deterministic historical replay to the verified Parquet/DuckDB engine: reported operation states, actual robot observations, source-linked timelines and a separate retrospective reconciliation interface.

The source is **one physical wheel.me AMR in a KTH laboratory**, executing **experimentally generated jobs, deadlines and station waiting times**. It is not commercial Geek+ warehouse data or a fleet deployment. Cleaned telemetry is an upstream retrospectively curated subset; raw telemetry is also an archived/postprocessed recording. Neither is guaranteed to reproduce the exact live operator information set.

Phase 02 corrections were validated and [PR #15](https://github.com/hajarmrifag/relay/pull/15) merged with development history preserved; [gate #14](https://github.com/hajarmrifag/relay/issues/14) is approved and closed. Phase 03 [draft PR #23](https://github.com/hajarmrifag/relay/pull/23) is on `codex/phase03-historical-replay` and stops at [review gate #22](https://github.com/hajarmrifag/relay/issues/22). Main retains the merged Phase 02 implementation until Phase 03 review.

## Replay capabilities

- Generation-pinned sessions with explicit shift and raw/cleaned selection; play/pause, virtual speed, inclusive seek, tied-timestamp steps in both directions and reset.
- Deterministic reduction of explicit lifecycle/outcome changes, dispatcher controls and denied-start reports, with notices for inconsistent or unsupported evidence.
- Actual position/orientation, velocity, charge, navigation and diagnostic samples, retaining observation age, original timestamps and exact Parquet references. No interpolation or continuously verified physical-state claim.
- Unified chronological retrieval with time/type/operation/subsystem filters and stable source ordering. Cross-source serialization does not establish causality or synchronized clocks.
- Separate snapshot reconciliation; final records, unproven historical associations and QA labels never enter playback payloads.
- Measured session buffering and configurable dispatch-prefix checkpoints. No new database connection or whole-generation hash per frame.

[Replay API and CLI](docs/REPLAY.md) · [Recorded demonstrations](docs/REPLAY_EXAMPLES.md) · [Phase 03 handoff](docs/PHASE03_REVIEW.md) · [Architecture decisions](docs/adr/)

## Run the actual recorded examples

Python **3.14**, Git and a local macOS/Linux filesystem are required.

```bash
git clone --branch codex/phase03-historical-replay https://github.com/hajarmrifag/relay.git
cd relay
make setup download engine-ingest
make replay-examples
make test
make lint typecheck build
make verify-phase03 verify-phase02 verify-reproducibility
```

Downloaded data and analytical generations stay under ignored `.local/`. The downloader fetches the approved KTH MoRoOp **1.1.0** archive, validates exact hashes and never substitutes fabricated data. Repeated ingestion is idempotent; publication is atomic, schema-validated and recoverable after interrupted staging. See [engine contracts](docs/ENGINE.md).

```bash
# A recorded failure becomes known at its inclusive observation boundary.
.venv/bin/relay replay --shift 2026_07_27_evening --variant raw \
  --operation 26515ac5-cdb6-4001-aca2-5ecc89466bdf \
  --seek 2026-07-27T19:08:26.300000Z

# Supply elapsed time explicitly to the deterministic virtual clock.
printf '%s\n' 'forward 5' 'play 2' 'advance 0.5' 'pause' 'backward 1' 'quit' | \
  .venv/bin/relay replay --shift 2026_07_31_morning --variant raw --interactive
```

CLI output is JSON (interactive commands use JSONL), with structured stderr errors. Timezone-aware cutoffs are mandatory and inclusive. `--access-cutoff` fixes a session ceiling; `--checkpoint-interval 0` selects the reference baseline. `--commands file.json` supports reproducible control scripts. The [four demonstrations](reports/phase03/examples/index.json) cover recorded success, the July 27 timeout, July 31 obstruction/timeout overlap and an unresolved charging outcome, with actual PNG/SVG timelines and per-sample evidence.

## Measured evidence and evaluation

| Recorded source or evaluation | Actual result |
|---|---:|
| Pinned Parquet files / recorded shifts | 47 / 9 |
| Jobs / operations | 1,382 / 4,815 |
| Dispatch events | 19,352 |
| Raw / cleaned robot observations | 140,386 / 137,427 |
| Observed terminal outcomes | 4,813 / 4,815 (99.958463%) |
| Terminal outcomes agreeing with final snapshots | 4,813 |
| End-of-recording histories without a terminal outcome | 2 |
| Recorded outcome disagreements | 0 |

[Evaluation results](reports/phase03/evaluation.json) cover every shift and operation independently for each telemetry variant; the same campaign is not counted twice. Exact terminal boundaries, both telemetry variants and source-row evidence are checked. Agreement is between recorded sources, **not independent physical diagnostic accuracy**. The two unknown historical outcomes remain unknown even though separate final snapshots report SUCCESS.

The preserved [Phase 02 SQL investigations](docs/SQL_INVESTIGATIONS.md) reproduce **8 timeout operations**, **39 denied starts** and **70 selected leaf diagnostic reports**. Start-request retry metadata stays distinct from final operation retry counts, which are all zero. No execution retry/recovery history is generated. Sparse observations establish neither continuous obstruction/network-outage duration nor root cause.

## Actual software performance and verification

On the recorded **Apple M5, 16 GiB** host, the measured default replay configuration initialized in a median **177.267 ms**. Warm median forward/backward seeks were **0.258 / 0.236 ms**, and frame generation **0.060 ms**. Raw samples, sample counts, disabled-checkpoint comparison, throughput and fresh-process memory measurements are retained. OS caches were not flushed; this is one local shift workload, not a fleet scalability claim.

[Replay benchmark methodology and results](docs/REPLAY_BENCHMARKS.md) · [Raw samples](reports/phase03/benchmark.json) · [Preserved Phase 02 measurements](docs/BENCHMARKS.md)

The combined local suite passed **110 tests**, including ingestion failure recovery/corruption/schema drift, references and cross-job dependencies, timezone/inclusive boundaries, future-state and QA isolation, all-shift replay, cached seek equivalence, generation pinning, tied timestamps, all eight timeouts, both unresolved outcomes, resource reuse and CLI controls. Controlled artificial fixtures are labelled software-only and excluded from operational metrics. Typing, lint, formatting, wheel build and offline installed-wheel replay smoke checks pass.

[Test output](reports/phase03/test_output.txt) · [Replay reproduction checks](reports/phase03/reproduction.json) · [Wheel smoke](reports/phase03/wheel_smoke.json) · [CI](https://github.com/hajarmrifag/relay/actions)

```bash
make replay-evaluate           # Actual all-shift evaluation to .local/
make replay-benchmark          # New measured timings to .local/; results vary
make reproduce                 # Original Phase 01 analysis and figures
make verify-reproducibility    # Exact hashes of 29 original artifacts
```

## Evidence boundaries and review

There is no frontend, chatbot, predictive model, live robot controller, automatic remediation or CODECO adapter. Independent physical fault ground truth is unavailable. Last reported lifecycle, execution outcome and current physical state stay separate. The [coordinate investigation](docs/COORDINATE_SEMANTICS.md) supports time-domain sample plots without invented warehouse geometry or angular-unit assumptions.

Atomic ingestion targets a local POSIX filesystem; distributed coordination, production services and automatic old-generation cleanup remain outside scope. Session buffers contain one selected shift; future records remain private until the cursor admits them. API separation prevents accidental leakage, not deliberate inspection by the local file owner. Reconciliation is explicitly retrospective.

[Phase 03 review gate](docs/PHASE03_REVIEW.md) · [Phase 02 closeout](docs/PHASE02_CLOSEOUT.md) · [GitHub backlog](docs/BACKLOG.md)

## Preserved foundations and attribution

[Sources and licences](DATA_SOURCES.md) · [Source dictionary](DATA_DICTIONARY.md) · [Frozen Phase 01 audit](docs/DATA_AUDIT.md) · [Original scope](docs/PROJECT_SCOPE.md) · [Architecture proposal](docs/ARCHITECTURE_PROPOSAL.md) · [Phase 01 approval](docs/PHASE01_REVIEW.md)

Based on **MoRoOp 1.1.0**, Jan-Felix Klein and contributors, KTH Royal Institute of Technology, [version DOI](https://doi.org/10.71775/kth.sng0b-6s915), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). RELAY adds analytical caches, deterministic reduction, evidence selection, SQL investigations and visualisations; original source bytes are unchanged. The [pinned paper](https://arxiv.org/abs/2610.02428v1) and [file manifest](provenance/files.sha256.json) document provenance. RELAY code is [MIT licensed](LICENSE); source-derived outputs retain CC BY 4.0. No endorsement is implied. No LLM substitutes for parsing, arithmetic, operational labels or evaluation.
