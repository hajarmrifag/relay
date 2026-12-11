# GitHub milestones and backlog

Phase 01 is implemented locally and published incrementally. The review gate remains open; proposed Phase 02 issues are not implementation authorization. The issue definitions are in `docs/backlog.json`; `scripts/sync_backlog.py` idempotently creates missing milestones/issues without closing the review gate.

- [Phase 01 — Evidence and review gate](https://github.com/hajarmrifag/relay/milestone/1)
- [Phase 02 — Proposed work after review](https://github.com/hajarmrifag/relay/milestone/2)

| Issue | Milestone | Recorded state |
| --- | --- | --- |
| [1: Verify sources and pin the primary dataset](https://github.com/hajarmrifag/relay/issues/1) | Phase 01 — Evidence and review gate | CLOSED |
| [2: Audit all Parquet tables and recorded operational disruptions](https://github.com/hajarmrifag/relay/issues/2) | Phase 01 — Evidence and review gate | CLOSED |
| [3: Audit reference-time leakage and define temporal access rules](https://github.com/hajarmrifag/relay/issues/3) | Phase 01 — Evidence and review gate | CLOSED |
| [4: Document evidence-based scope and architecture](https://github.com/hajarmrifag/relay/issues/4) | Phase 01 — Evidence and review gate | CLOSED |
| [5: Phase 01 review gate: approve supported scope and resolve limitations](https://github.com/hajarmrifag/relay/issues/5) | Phase 01 — Evidence and review gate | OPEN |
| [6: Specify event-time replay and uncertain state handling](https://github.com/hajarmrifag/relay/issues/6) | Phase 02 — Proposed work after review | OPEN |
| [7: Define and evaluate evidence-based incident rules](https://github.com/hajarmrifag/relay/issues/7) | Phase 02 — Proposed work after review | OPEN |
| [8: Design a minimal evidence store and incident API](https://github.com/hajarmrifag/relay/issues/8) | Phase 02 — Proposed work after review | OPEN |
| [9: Resolve upstream documentation and lifecycle discrepancies](https://github.com/hajarmrifag/relay/issues/9) | Phase 02 — Proposed work after review | OPEN |
| [10: Investigate CODECO as a separate future adapter](https://github.com/hajarmrifag/relay/issues/10) | Phase 02 — Proposed work after review | OPEN |
| [11: Plan leakage-safe evaluation and portfolio claims](https://github.com/hajarmrifag/relay/issues/11) | Phase 02 — Proposed work after review | OPEN |
