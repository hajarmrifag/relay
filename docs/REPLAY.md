# Historical replay contracts and CLI

RELAY 0.3.0 replays recorded operational knowledge from MoRoOp 1.1.0. A session holds one verified immutable observations generation, one released shift and an explicit raw/cleaned telemetry variant. It never opens the snapshot database. Reconciliation is a separate, deliberately retrospective interface. Existing [engine and evidence interfaces](ENGINE.md) remain available.

## Start and control a session

```bash
make setup download engine-ingest
.venv/bin/relay replay --shift 2026_07_27_evening --variant raw \
  --operation 26515ac5-cdb6-4001-aca2-5ecc89466bdf \
  --seek 2026-07-27T19:08:26.300000Z

# A deterministic virtual clock: advance supplies elapsed seconds explicitly.
printf '%s\n' 'forward 5' 'play 2' 'advance 0.5' 'pause' 'backward 1' 'reset' 'quit' | \
  .venv/bin/relay replay --shift 2026_07_27_evening --variant raw --interactive

# Actual four-case traces and PNG/SVG observation timelines.
make replay-examples
make replay-evaluate
make verify-phase03 verify-phase02
make replay-benchmark
```

Interactive mode returns one JSON line per command and a final close message. It accepts `seek ISO`, `forward N`, `backward N`, `reset`, `play SPEED`, `pause`, `advance SECONDS`, `speed N`, `frame`, `quit`. Play sets a flag; it has no autonomous wall-clock thread. Clients supply elapsed time to `advance`. This is a usable deterministic investigation CLI, rather than a live-stream simulator.

For scripted replay, `--commands path.json` accepts an array such as:

```json
[{"action":"seek","at":"2026-07-27T19:03:26.190000Z"},
 {"action":"play","speed":2},
 {"action":"advance","elapsed_seconds":0.5},
 {"action":"pause"}, {"action":"backward","count":1}]
```

`--output file.json` writes the resulting trace. `--operation ID` focuses frame output without inventing an observation-to-operation association. `--access-cutoff ISO` fixes an immutable inclusive access ceiling; controls and timeline retrieval cannot cross it. `--checkpoint-interval 0` disables the measured default of 128 dispatch events. A JSON argument/file error emits a structured stderr error with a corrective hint and exits 2.

## Reusable Python interface

```python
from pathlib import Path
from relay.replay import ReplaySession

with ReplaySession(Path('.local/engine'), '2026_07_31_morning', 'raw',
                   access_cutoff='2026-07-31T10:00:00Z') as replay:
    frame = replay.seek('2026-07-31T09:00:00+00:00')
    replay.play(2)
    frame = replay.advance(0.5)
    replay.pause()
    frame = replay.step_backward()
    page = replay.timeline(kind='robot', diagnostic_subsystem='/Network', limit=10)
    if page.entries:
        original = replay.evidence.resolve(page.entries[0].evidence)
```

`ReplayFrame`, `OperationState`, `Reported`, `RecordedRobot`, `TimelineEntry` and playback status are typed dataclasses. `operation(ID)` returns an admitted reported operation or `None` if not yet observed; it does not reveal future operation IDs. A frame contains context, cursor, operations, last dispatcher control, last recorded robot observation, its age in seconds, explicit unknown physical state and reducer notices. Robot values include position/orientation, velocity, wheel charge states, navigation identifiers, exact embedded next-goal nanoseconds, charging flags, uptime and expanded diagnostic reports. Each carries original-record evidence; fields not independently interpreted stay in their source representation.

`timeline(since=..., until=..., kind=..., operation_id=..., diagnostic_subsystem=..., limit=..., offset=...)` returns paginated dispatch/robot records from admitted inclusive history. Timezone-aware timestamps are converted to UTC. Kind is `dispatch` or `robot`; subsystem matching is a literal diagnostic-name prefix. Operation filtering returns dispatch records only: robot observations have no direct recorded operation identifier, so RELAY does not attach them heuristically. Combined incompatible filters return an empty result. Pagination has stable offset order for a fixed generation/cursor/filter.

Every evidence reference retains dataset/version, transformation version, shift, source table/identifier, original file SHA-256, row and diagnostic fragment when applicable. `replay.evidence` issues a resolver bounded at the current inclusive cursor. A previously issued resolver retains its own cutoff; seeking backwards does not revoke references already retrieved under a later cutoff. This is a local analysis API, not an authorization or revocation boundary. Full generation verification occurs once when opening the session. Resolving original source evidence may independently verify its source file; frames do not rehash the generation.

## Time, ordering and uncertainty

The cursor begins one microsecond before the first recorded timestamp, with no admitted records. Recording bounds are archive metadata and are labelled separately from historical knowledge. End includes observations actually present in that shift's source files, including recording overruns; it is not an assumed shift length. Sessions never cross into another shift. Reset/seek/step pause playback. Advancing while paused leaves the cursor unchanged; advancing past the end clamps and pauses.

A forward or backward step admits/removes a complete equal-timestamp batch. Individual tied records remain available on the timeline. Dispatch events reduce in original observation-time/source-file/row order. Unified ordering uses observation time, dispatch before robot on ties, then original source-file/row. This is deterministic serialization, not established causal ordering, clock synchronization or calibrated communication latency. Observation timestamps and embedded controller times stay separate. An embedded future timestamp inside a record already observed does not make that record future evidence.

Only explicit lifecycle changes are reduced. Only explicit terminal events can report an outcome. Denied-start counts and request-retry metadata are distinct from execution retries. Dispatcher started/stopped/paused/resumed messages record last reported control; they do not establish physical robot activity. Unknown event types, missing operation references, contradictory old values, invalid changes and nonterminal outcome changes produce source-linked notices. An unknown terminal outcome remains unknown, including both incomplete charging histories. No transition, event, retry or physical state is generated from an absence or final snapshot.

`Reported.status` uses the existing availability vocabulary: observed (explicit source value), unknown (evidence does not establish a result), missing (expected source content absent), unavailable (no admissible report/interface), not_applicable (field has no meaning for that record). Reasons accompany statuses. Absent robot observations are `None` with no age; the system does not substitute a zero-valued position. Source categorical strings such as `None` remain recorded values, not Python nulls. Existing nullable navigation fields retain source nulls rather than inferred destinations.

Robot observations are last recorded samples with timestamps and age. There is no interpolation, synthetic trajectory or continuity guarantee. [Coordinate and unit evidence](COORDINATE_SEMANTICS.md) bounds spatial interpretation. Cleaned rows are an upstream retrospectively curated subset, not the exact historical live operator information set; raw rows are also an archived/postprocessed recording. Neither variant is added to the other.

## Separate reconciliation

```bash
.venv/bin/relay replay-reconcile --shift 2026_07_29_morning --variant raw \
  --at 2026-07-29T10:00:00Z --output .local/reconciliation.json
```

Python: `from relay.replay.reconciliation import reconcile; report = reconcile(replay)`. It opens snapshots from the same pinned generation even if a newer generation has since been published. It compares explicit historical outcomes with final records. At intermediate cutoffs a missing outcome is `not_yet_observed_by_cutoff` or `unfinished_or_unresolved_by_cutoff`; only the full recorded horizon permits `end_of_recording_terminal_evidence_absent`. Full-horizon absence does not establish a logging cause, failure, lost message or physical completion time. Playback has no reconciliation/snapshot method or retrospective payload fields. Snapshot associations and QA labels remain outside the historical interface.

[Measured performance](REPLAY_BENCHMARKS.md) · [Recorded demonstrations](REPLAY_EXAMPLES.md) · [Evaluation and review gate](PHASE03_REVIEW.md)
