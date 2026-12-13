# GitHub milestones and backlog

Phase 01 and Phase 02 were approved for their defined scopes. Phase 02 PR #15 was merged with its incremental history preserved; gate #14 is closed. Phase 03 implementation is tracked below and stops at open review gate #22. Deferred work remains separate. The recorded issue definitions are in `docs/backlog.json`. `scripts/sync_backlog.py` refreshes this snapshot read-only; it does not create, rename or close issues.

- [Phase 01 — Evidence and review gate](https://github.com/hajarmrifag/relay/milestone/1)
- [Phase 02 — Operational data engine](https://github.com/hajarmrifag/relay/milestone/2)
- [Deferred — source clarification and CODECO](https://github.com/hajarmrifag/relay/milestone/3)
- [Phase 03 — Historical replay engine](https://github.com/hajarmrifag/relay/milestone/4)

| Issue | Milestone | Recorded state |
| --- | --- | --- |
| [1: Verify sources and pin the primary dataset](https://github.com/hajarmrifag/relay/issues/1) | Phase 01 — Evidence and review gate | CLOSED |
| [2: Audit all Parquet tables and recorded operational disruptions](https://github.com/hajarmrifag/relay/issues/2) | Phase 01 — Evidence and review gate | CLOSED |
| [3: Audit reference-time leakage and define temporal access rules](https://github.com/hajarmrifag/relay/issues/3) | Phase 01 — Evidence and review gate | CLOSED |
| [4: Document evidence-based scope and architecture](https://github.com/hajarmrifag/relay/issues/4) | Phase 01 — Evidence and review gate | CLOSED |
| [5: Phase 01 review gate: approve supported scope and resolve limitations](https://github.com/hajarmrifag/relay/issues/5) | Phase 01 — Evidence and review gate | CLOSED |
| [6: Implement cutoff-safe observation queries and explicit unknown states](https://github.com/hajarmrifag/relay/issues/6) | Phase 02 — Operational data engine | CLOSED |
| [7: Investigate recorded timeout, denied-start and diagnostic evidence in SQL](https://github.com/hajarmrifag/relay/issues/7) | Phase 02 — Operational data engine | CLOSED |
| [8: Implement atomic versioned DuckDB/Parquet evidence engine](https://github.com/hajarmrifag/relay/issues/8) | Phase 02 — Operational data engine | CLOSED |
| [9: Resolve upstream documentation and lifecycle discrepancies](https://github.com/hajarmrifag/relay/issues/9) | Deferred — source clarification and CODECO | OPEN |
| [10: Investigate CODECO as a separate future adapter](https://github.com/hajarmrifag/relay/issues/10) | Deferred — source clarification and CODECO | OPEN |
| [11: Enforce temporal and QA isolation without predictive benchmarks](https://github.com/hajarmrifag/relay/issues/11) | Phase 02 — Operational data engine | CLOSED |
| [12: Validate ingestion failure recovery and evidence contracts](https://github.com/hajarmrifag/relay/issues/12) | Phase 02 — Operational data engine | CLOSED |
| [13: Measure ingestion and representative query performance](https://github.com/hajarmrifag/relay/issues/13) | Phase 02 — Operational data engine | CLOSED |
| [14: Phase 02 review gate: operational data engine](https://github.com/hajarmrifag/relay/issues/14) | Phase 02 — Operational data engine | CLOSED |
| [16: Implement deterministic replay sessions and unified timeline](https://github.com/hajarmrifag/relay/issues/16) | Phase 03 — Historical replay engine | OPEN |
| [17: Implement evidence-backed operation and dispatcher reduction](https://github.com/hajarmrifag/relay/issues/17) | Phase 03 — Historical replay engine | OPEN |
| [18: Reconcile and evaluate all nine shifts and 4815 operations](https://github.com/hajarmrifag/relay/issues/18) | Phase 03 — Historical replay engine | OPEN |
| [19: Measure replay buffering checkpoint and memory tradeoffs](https://github.com/hajarmrifag/relay/issues/19) | Phase 03 — Historical replay engine | OPEN |
| [20: Publish recorded replay CLI demonstrations and timeline figures](https://github.com/hajarmrifag/relay/issues/20) | Phase 03 — Historical replay engine | OPEN |
| [21: Validate replay boundaries isolation checkpoints and source evidence](https://github.com/hajarmrifag/relay/issues/21) | Phase 03 — Historical replay engine | OPEN |
| [22: Phase 03 review gate: historical replay engine](https://github.com/hajarmrifag/relay/issues/22) | Phase 03 — Historical replay engine | OPEN |
