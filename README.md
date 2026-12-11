# RELAY

**Robotics Operations Intelligence and Incident Response**

An engineering portfolio project investigating how recorded robot telemetry, job dependencies and dispatcher events can support reliable operational troubleshooting. Phase 01 establishes a reproducible evidence base and stops at the review gate.

The source is **one physical wheel.me AMR in a KTH laboratory**, executing **experimentally generated jobs and station waiting times**. It is not commercial Geek+ warehouse data, a robot fleet deployment, or representative industrial reliability evidence. No frontend, chatbot or complete backend is implemented.

## Verified findings

Computed from the pinned **MoRoOp 1.1.0** archive, across all **47 Parquet files**:

| Evidence | Actual result |
|---|---:|
| Jobs | 1,382 |
| Operations | 4,815 |
| Dispatch events | 19,352 |
| Robot observations: raw / cleaned | 140,386 / 137,427 |
| Failed jobs / operations | 8 / 8 |
| Operations with recorded retries | 0 |
| Obstruction observations retained in cleaned data | 207 |
| Successful operations missing terminal dispatch events | 2 |
| Duplicate source keys / unresolved references | 0 / 0 |
| Validated dependency edges / cross-job edges | 3,488 / 55 |

The distinction between lifecycle and outcome matters: every job is `COMPLETED`, including failed jobs. All failed operations have `TIMEOUT` termination reasons. Denied start requests are not recorded retries. The missing terminal events prevent completely certain event-only replay.

A documented case on **31 July 2026** has `GoalObstructed` observations during operation `a0d6009d-6aea-4d3d-9f73-641f28711fdc`, which ends with `TIMEOUT`. Sparse observation times establish reported obstruction and temporal overlap; they do not prove a continuously blocked interval or root cause.

![Recorded timeout evidence](figures/04_recorded_timeout.png)

## Read the evidence

- [Data sources, versions, licences and attribution](DATA_SOURCES.md)
- [Actual schemas and field dictionary](DATA_DICTIONARY.md)
- [Complete audit, measured statistics and incident records](docs/DATA_AUDIT.md)
- [Supported incident categories, evaluation limits and scope](docs/PROJECT_SCOPE.md)
- [Architecture proposal](docs/ARCHITECTURE_PROPOSAL.md)
- [Phase 01 review handoff and limitations](docs/PHASE01_REVIEW.md)
- [GitHub milestones and backlog](docs/BACKLOG.md)
- [Machine-readable reports](reports/) and [generated PNG/SVG figures](figures/)

Every measured table and figure comes from deterministic Python analysis. No LLM generates operational labels, fills missing records or computes metrics. The QA table is inspected as benchmark metadata; no benchmark accuracy or predictive model result is claimed.

## Reproduce Phase 01

Use Python **3.14** and Git. Run from this repository root:

```bash
git clone https://github.com/hajarmrifag/relay.git
cd relay
make setup
make download
make reproduce
make test
make verify-reproducibility
```

`make setup` creates `.venv` and installs the exact package versions in `requirements.lock.txt`. `make download` retrieves the 14.9 MB archival ZIP and verifies both the published MD5 and locked SHA-256 before extraction. Default storage is ignored `.local/datasets/moroop-1.1.0/`. No authentication token is needed for the primary dataset. Network access is required for setup and download; analysis and tests run locally afterward.

Individual commands:

```bash
.venv/bin/python scripts/download_data.py
.venv/bin/python scripts/audit_data.py
.venv/bin/python scripts/extended_checks.py
MPLCONFIGDIR=.local/matplotlib .venv/bin/python scripts/plot_eda.py
.venv/bin/python scripts/render_docs.py
.venv/bin/python -m pytest -q --junitxml=reports/tests.xml
```

The scripts fail on inaccessible sources, invalid archives or hash mismatches. They do not substitute invented data. `scripts/verify_sources.py` is an explicit **upstream metadata refresh**, separate from reproducing the pinned release; inspect its changes before updating provenance. `scripts/sync_backlog.py` requires an authenticated `gh` CLI and writes to the project's GitHub milestones/issues; it is not part of data reproduction.

## Time and evidence boundaries

The QA benchmark reference time is **2026-07-31T23:00:00Z, inclusive**. The downloaded campaign extends beyond it: 21 jobs, 70 operations, 280 dispatch events and 2,197 raw robot observations were created later. Final-state fields also leak later outcomes during earlier replay. The audit quantifies this, and tests cover inclusive cutoffs and conservative creation-time feature projection.

Robot observations are irregular because the source stored only changes. The longest within-shift raw interval is 189.99 seconds. A telemetry gap is not proof of an outage. Raw and cleaned tables are overlapping representations of the same experiment. Generated deadlines and station times are not measured commercial service levels or worker productivity.

## Validation and review gate

The local suite passed **18 tests** at delivery. It checks archive/file hashes, actual row counts, schema consistency, keys, JSON parsing, references, dependency graphs/order, timestamps, cleaned physical ranges, preserved obstruction evidence, failures/retries, known lifecycle gaps and temporal access boundaries. See [test output](reports/test_output.txt). The known-gap test explicitly characterises two missing terminal events; passing it does not make the event log complete. The GitHub workflow independently runs download, reproduction and validation; inspect the [Actions page](https://github.com/hajarmrifag/relay/actions) for its actual status.

[Phase 01 review gate: issue #5](https://github.com/hajarmrifag/relay/issues/5) remains open. Proposed Phase 02 work is tracked separately and has not begun. Remaining limitations include missing terminal events, uncalibrated clocks, sparse failure evidence, incomplete upstream QA-methodology documentation and no independent physical incident ground truth. Hugging Face mirror byte identity could not be established after interrupted metadata transfers; the verified KTH download is the audited source.

## Attribution

Based on **MoRoOp 1.1.0**, Jan-Felix Klein and contributors, KTH Royal Institute of Technology, [version DOI](https://doi.org/10.71775/kth.sng0b-6s915), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). RELAY adds aggregate audits, incident evidence selection and visualisations; source data is unchanged. See the [paper](https://arxiv.org/abs/2610.02428v1), [full provenance](DATA_SOURCES.md) and [file manifest](provenance/files.sha256.json). RELAY code is [MIT licensed](LICENSE); data-derived outputs retain CC BY 4.0. No endorsement is implied.
