# Phase 02 operational data engine

The engine is an installable Python package for verified offline observations and retrospective investigation. It is not a running service. Its source is the approved KTH MoRoOp 1.1.0 archive; no generated software-test fixture enters operational results.

## Reproduce and install

Run from the repository root with Python 3.14:

```bash
make setup
make download
make engine-ingest
make engine-investigate
make test
make lint typecheck build
make verify-reproducibility
```

`requirements.lock.txt` preserves Phase 01 pins. `requirements-engine.lock.txt` pins the engine/build/type-check environment. `make setup` installs the editable package with local build tooling. `make build` creates a wheel containing SQL resources and no datasets/databases. The CLI may also be installed from that wheel; pass `--project /path/to/relay` to ingestion when outside the checkout, since the reviewed contracts remain the existing repository artifacts.

Default source: `.local/datasets/moroop-1.1.0/`, containing the locked archive and `data/`. Default store: `.local/engine/`. Ingestion does not download or silently upgrade data; use the existing Phase 01 downloader. Archives, Parquet copies, analytical databases, staging and benchmark stores remain outside Git history.

## Package and storage boundaries

| Module/resource | Responsibility |
|---|---|
| contracts.py | Load original release/schema/count contracts; verify bytes and exact inventory |
| storage.py | Kernel writer lock, immutable reader generations, orphan recovery and atomic pointer publication |
| ingest.py | Verified copying, schema initialization, typed loading, normalization and validation |
| sql/001_*.sql | Reproducible version 1 schemas, typed views and schema checksums |
| models.py | Typed query/evidence DTOs, availability vocabulary, strict cutoff and variant validation |
| query.py | Historical observation API and explicit retrospective snapshot/investigation API |
| evidence.py | Original Parquet row resolution with hash, ID, row, scope and time checks |
| errors.py / cli.py | Stable error envelopes, JSON CLI responses and structured stderr logs |
| benchmark.py | Actual software measurements with raw samples and cache qualifications |

A published store contains `current.json` and `generations/<fingerprint-prefix>-<unique-id>/`. Each generation contains `observations.duckdb`, `snapshots.duckdb`, a manifest and immutable copies of all verified Parquet files. The database is a materialized analytical cache backed by those preserved Parquet bytes; it does not depend on mutable external Parquet paths. QA bytes are retained for archive integrity but QA values are never loaded into either database or returned by an evidence interface.

Within each database, `source` holds typed records, `analytical` exposes typed/expanded views and diagnostics, and `provenance` records source hashes/URLs, dataset/version, schema migration checksum and transformation identity. Each source-derived row includes dataset, version, shift, source path, SHA-256, zero-based source row and transform version. Diagnostic entries add their original array index. Original JSON strings and nanosecond goal timestamps remain available in exact source evidence; normalized goal time is an integer nanosecond value.

Observations tables contain dispatch events and explicitly separate raw/cleaned robot data. Snapshot tables contain jobs, operations and kits, with parsed job/operation specifications, membership and dependencies. Expanded diagnostics are materialized per variant for repeat query use. They are repeated status reports, not independent incident labels. No combined raw-plus-cleaned robot count is offered.

## CLI commands

All historical commands require an explicit timezone-aware, inclusive cutoff. Query responses include evidence and availability semantics; paginated responses include `has_more` and `next_offset`. Limits are 1–10000. Errors return nonzero status and structured stderr JSON with code, message, hint and context. Ingestion logs include start, file load, reuse/publication and aborted-stage records.

```bash
# Verified reuse; --rebuild publishes a new immutable generation.
relay ingest --source .local/datasets/moroop-1.1.0 --store .local/engine

# Historical lifecycle evidence, with terminal outcome unknown for this actual gap.
relay history --shift 2026_07_29_morning \
  --operation 5cb16259-896d-4bac-93b0-ea40080f5ef8 \
  --cutoff 2026-08-01T00:10:00Z

relay events --shift 2026_07_27_evening --event-type operation_start_denied \
  --cutoff 2026-07-31T23:00:00Z --limit 100 --offset 0

relay robots --shift 2026_07_31_morning --variant cleaned \
  --since 2026-07-31T12:18:25Z --cutoff 2026-07-31T12:23:26Z

relay diagnostics --shift 2026_07_27_evening --variant cleaned \
  --name '/Network/MQTT client' --level Error --cutoff 2026-07-31T23:00:00Z

# Explicit retrospective interfaces; these are not historical state queries.
relay snapshot --entity operation --shift 2026_07_27_evening \
  --id 26515ac5-cdb6-4001-aca2-5ecc89466bdf

relay dependencies --shift 2026_07_27_evening \
  --operation 26515ac5-cdb6-4001-aca2-5ecc89466bdf --direction ancestors

relay investigations --cutoff 2026-08-01T00:10:00Z --variant cleaned \
  --output reports/phase02/investigations.json

relay benchmark --store .local/benchmark-engine --runs 3 --warm-runs 7 \
  --output reports/phase02/benchmark.json
```

`raw` and `cleaned` are the only robot/diagnostic variants and selection is mandatory. A missing source value returns missing; it is not automatically zero or not-applicable. The literal stuck reason `None` is a category. Future scheduled/goal timestamp values in an admitted observation are retained as values; cutoff filtering uses source observation time, not these clocks.

## Reusable Python interfaces

```python
from pathlib import Path
from relay.query import HistoricalEngine, SnapshotEngine

store = Path('.local/engine')
with HistoricalEngine(store, '2026-07-31T23:00:00Z') as historical:
    page = historical.events('2026_07_27_evening', event_type='operation_failed')
    evidence = historical.evidence.resolve(page.items[0].evidence)
    # evidence.record is the original Parquet row, with source URL/hash/ID/row.

with SnapshotEngine(store) as retrospective:
    bundle = retrospective.bundle(
        '2026_07_27_evening', '26515ac5-cdb6-4001-aca2-5ecc89466bdf',
        cutoff='2026-07-31T23:00:00Z',
    )
    # bundle.operation and bundle.job are final snapshots.
    # bundle.dispatch_history admits only events by the requested cutoff.
    # Dependency edges retain source IDs and mark historical availability unavailable.
    findings = retrospective.investigate('timeouts', '2026-08-01T00:10:00Z')
    original = retrospective.evidence.resolve(findings.rows[0].evidence[0])
```

`SnapshotEngine.dependencies` supports direct edges, ancestors and descendants. Cross-job edges are retained; graphs never silently span shifts. `bundle` pins the same generation for every component even if another writer publishes during the call. Context managers close readers; each reader owns its connection and is intended for synchronous use, not shared concurrent use across threads.

To use the evidence CLI, save an exact returned EvidenceRef as JSON (e.g. with `json.dumps(dataclasses.asdict(ref))`), then run:

```bash
relay evidence --mode historical --cutoff 2026-07-31T23:00:00Z \
  --reference .local/evidence-reference.json
```

Historical evidence rejects future observations, snapshot rows and QA labels even if a caller supplies a valid file hash. The retrospective mode explicitly permits snapshot evidence but still rejects QA labels. This is a data/interface boundary, not access control against the local file owner.

## Schema and failure contract

The reviewed schema is initialized reproducibly and its SQL checksum is recorded. Published generations are never migrated in place. A new schema/transform requires a new generation and compatible reader; readers reject unsupported schema versions. Idempotency fingerprints include source contracts, initialization SQL, ingestion/storage code and software versions.

Ordinary pre-publication failures preserve the existing current generation. SIGKILL leaves at most private staging, recovered under the next writer lock. A post-pointer sync failure reports `PUBLICATION_UNCERTAIN`: the complete generation may be visible, and durability is unconfirmed. It must not be reported as a rollback. `STORE_CORRUPT`, source/schema/hash drift and missing evidence produce actionable failures; the engine never fabricates missing data or silently repairs provenance.

Reader creation verifies generation artifact hashes; evidence lookup rechecks source Parquet identity. This integrity cost is included in reported open/reuse timings. Old generations are deliberately retained. Inspect reader use before manually removing old generations; the project has no automatic garbage collector or distributed filesystem guarantee.

See [ADRs](adr/), [measured investigations](SQL_INVESTIGATIONS.md), [benchmarks](BENCHMARKS.md), and the [Phase 02 review handoff](PHASE02_REVIEW.md).

Cleaned-telemetry qualification from the Phase 02 targeted review: cleaned rows form an upstream retrospectively curated subset. Their membership is not proven available to a live operator at each observation time. A cleaned-data cutoff query is retrospective replay of that selected subset, not an exact reconstruction of the live operator information set. Raw data is also an archived/postprocessed recording. See [closeout decisions](PHASE02_CLOSEOUT.md).
