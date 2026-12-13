# Phase 01 review handoff

Phase 01 was reviewed and approved on 11 December 2026 for the defined Phase 02 engine scope. [Gate #5 is closed as approved](https://github.com/hajarmrifag/relay/issues/5#issuecomment-7617874579). The original delivery record below describes Phase 01 as delivered; the subsequent decisions are in [ADR 001](adr/001-phase02-boundaries.md).

## Delivered and validated

All requested documents, the pinned archival download, per-file hashes, deterministic audit/analysis scripts, direct data validation tests, generated reports and five exploratory figures in PNG/SVG are present. Source data is excluded from Git. The repository is public under [hajarmrifag/relay](https://github.com/hajarmrifag/relay).

- Local validation: 18 tests passed; no failures or skipped tests. See `reports/test_output.txt` and `reports/tests.xml`.
- Reproduction: 29 measured artifacts reproduced with identical SHA-256 values; zero differences. See `reports/reproducibility.json` and `make verify-reproducibility`.
- Lint and formatting checks pass.
- Fresh Linux CI for the initial full handoff commit `efb870c` [passed all steps](https://github.com/hajarmrifag/relay/actions/runs/48733831461). The final handoff commit triggers the same workflow; its status is on the [Actions page](https://github.com/hajarmrifag/relay/actions).
- Source, audit, temporal and scope issues #1–#4 are completed. Both milestones remain open; #5 is the Phase 01 review gate, and #6–#11 are unimplemented future proposals.

## Evidence to review

The audit establishes 1,382 jobs, 4,815 operations, 19,352 events, 140,386 raw and 137,427 cleaned robot observations. It identifies eight timeout failures, no positive retry counts, 207 obstruction observations and two absent terminal events. All source keys and tested references resolve; the dependency graph has 3,488 valid edges, including 55 cross-job edges. The full statistics, denominators, source IDs and qualifications are in [DATA_AUDIT.md](DATA_AUDIT.md).

The highlighted 31 July obstruction/timeout case supports a recorded condition and temporal overlap. It does not establish root cause or a continuously measured blockage interval. A separate MQTT disconnect diagnostic supports a reported disconnect at a specific observation, not a measured outage duration.

## Open limitations and review decisions

1. **Replay completeness:** two successful final charging-operation snapshots lack terminal dispatch events. Preserve an uncertain historical state rather than fabricating completion events.
2. **Temporal integrity:** observation time, embedded lifecycle time and robot goal time are distinct. Clock synchronisation is not calibrated. The inclusive QA reference time excludes later records. Final state, outcome, reasons, retry count, lifecycle times, membership lists and dependency revisions cannot serve as unqualified early features.
3. **Evaluation validity:** eight timeouts and no independent physical ground truth limit evaluation. Reading the same field used as the label is extraction, not independently measured diagnostic accuracy. No benchmark performance is reported.
4. **Sampling and curation:** change-triggered observations do not establish continuous state duration. The complete upstream cleaning criteria are not specified. Cleaning is not an anomaly label, and gaps are not confirmed outages.
5. **Source limits:** HF mirror byte identity was not established after interrupted metadata transfers; the KTH archive was downloaded, checksum verified and fully audited. The inspected paper covers 1.0.1 and does not supply a detailed QA evaluation protocol for 1.1.0.
6. **Scope:** one physical laboratory AMR with generated jobs/deadlines/waiting times is not a commercial Geek+ fleet. CODECO remains a separate, unaudited future source.

Review should approve supported incident categories, uncertainty handling, the temporal contract and the minimal offline architecture before implementation. The proposed architecture is in [ARCHITECTURE_PROPOSAL.md](ARCHITECTURE_PROPOSAL.md), and the detection/evaluation matrix is in [PROJECT_SCOPE.md](PROJECT_SCOPE.md).

## Incremental work history

| Commit | Completed work |
|---|---|
| c38c08d | Established Phase 01 scope and excluded source data from Git |
| 1e0e2ae | Pinned archival release, source provenance and hashes |
| a971e15 | Published measured audit reports and exploratory figures |
| a733440 | Added direct data validation and temporal access tests |
| efb870c | Published full dictionary, audit, scope, architecture and reproduction workflow |

The final handoff commit records completed issue states and the final conservative temporal-feature policy. `git log --oneline --reverse` provides the complete current history. No commits were backdated or squashed into fabricated historical activity.
