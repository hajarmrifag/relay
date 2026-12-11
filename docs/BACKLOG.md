# GitHub milestones and backlog

Phase 01 was reviewed and approved for the defined Phase 02 engine scope. Phase 02 implementation and deferred work are tracked in the milestones below; the Phase 02 review gate remains open. The recorded issue definitions are in `docs/backlog.json`. `scripts/sync_backlog.py` refreshes this snapshot read-only; it does not create, rename or close issues.

- [Phase 01 — Evidence and review gate](https://github.com/hajarmrifag/relay/milestone/1)
- [Phase 02 — Operational data engine](https://github.com/hajarmrifag/relay/milestone/2)
- [Deferred — source clarification and CODECO](https://github.com/hajarmrifag/relay/milestone/3)

| Issue | Milestone | Recorded state |
| --- | --- | --- |
| [1: Verify sources and pin the primary dataset](https://github.com/hajarmrifag/relay/issues/1) | Phase 01 — Evidence and review gate | CLOSED |
| [2: Audit all Parquet tables and recorded operational disruptions](https://github.com/hajarmrifag/relay/issues/2) | Phase 01 — Evidence and review gate | CLOSED |
| [3: Audit reference-time leakage and define temporal access rules](https://github.com/hajarmrifag/relay/issues/3) | Phase 01 — Evidence and review gate | CLOSED |
| [4: Document evidence-based scope and architecture](https://github.com/hajarmrifag/relay/issues/4) | Phase 01 — Evidence and review gate | CLOSED |
| [5: Phase 01 review gate: approve supported scope and resolve limitations](https://github.com/hajarmrifag/relay/issues/5) | Phase 01 — Evidence and review gate | CLOSED |
| [6: Implement cutoff-safe observation queries and explicit unknown states](https://github.com/hajarmrifag/relay/issues/6) | Phase 02 — Operational data engine | OPEN |
| [7: Investigate recorded timeout, denied-start and diagnostic evidence in SQL](https://github.com/hajarmrifag/relay/issues/7) | Phase 02 — Operational data engine | OPEN |
| [8: Implement atomic versioned DuckDB/Parquet evidence engine](https://github.com/hajarmrifag/relay/issues/8) | Phase 02 — Operational data engine | OPEN |
| [9: Resolve upstream documentation and lifecycle discrepancies](https://github.com/hajarmrifag/relay/issues/9) | Deferred — source clarification and CODECO | OPEN |
| [10: Investigate CODECO as a separate future adapter](https://github.com/hajarmrifag/relay/issues/10) | Deferred — source clarification and CODECO | OPEN |
| [11: Enforce temporal and QA isolation without predictive benchmarks](https://github.com/hajarmrifag/relay/issues/11) | Phase 02 — Operational data engine | OPEN |
| [12: Validate ingestion failure recovery and evidence contracts](https://github.com/hajarmrifag/relay/issues/12) | Phase 02 — Operational data engine | OPEN |
| [13: Measure ingestion and representative query performance](https://github.com/hajarmrifag/relay/issues/13) | Phase 02 — Operational data engine | OPEN |
| [14: Phase 02 review gate: operational data engine](https://github.com/hajarmrifag/relay/issues/14) | Phase 02 — Operational data engine | OPEN |
