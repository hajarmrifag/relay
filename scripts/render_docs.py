"""Render measured tables and audit narrative from deterministic outputs."""

import collections
import json
from pathlib import Path

import pandas as pd

ROOT = Path(".local/datasets/moroop-1.1.0/data")


def mdtable(headers, rows):
    def clean(v):
        return str(v).replace("|", "\\|").replace("\n", " ")

    return (
        "| "
        + " | ".join(headers)
        + " |\n| "
        + " | ".join(["---"] * len(headers))
        + " |\n"
        + "".join("| " + " | ".join(clean(v) for v in row) + " |\n" for row in rows)
    )


COMMON = {
    "id": "Source record identifier; UUID for jobs/operations/events; retained integer observation ID for robot tables; QA item ID for QA.",
    "created_at": "Record creation/observation timestamp in UTC. Job/operation record creation is not the availability time of its final outcome.",
    "payload": "JSON specification. Jobs contain job_type and sometimes kit_id; operations contain goal and applicable parameters. Generated workload/command specification.",
    "operations": "JSON ordered operation-ID list for this job. Membership references operations in the same shift.",
    "state": "Recorded lifecycle state in jobs/operations (final snapshot), or observed controller state in robot tables. COMPLETED does not imply SUCCESS.",
    "outcome": "Final recorded execution result; SUCCESS or FAILURE. Retrospective label, not a creation-time feature.",
    "termination_reason": "Recorded termination category. Job rows all use NONE even for failed jobs; failed operations use TIMEOUT.",
    "release_date": "Generated release timestamp; absent for charging and empty-box refill jobs. Null does not mean a failed release.",
    "start_time": "Final recorded execution-start timestamp; retrospective. Embedded dispatcher changes retain different precision.",
    "due_date": "Generated scheduled due timestamp for kit-supply jobs; charging/refill jobs have no due date. Future due dates can already be known.",
    "finish_time": "Final recorded completion timestamp; must not be exposed before completion is observed.",
    "priority": "Assigned operation priority (integer); not measured robot urgency.",
    "job_id": "Parent job UUID; join within dataset release and shift.",
    "dependencies": "JSON list of objects: id, depends_on_operation_id, dependency_type, created_at. FINISH_TO_START links include legitimate cross-job edges.",
    "retry_count": "Final recorded operation retry count. All values in this release are zero; denied start requests are a separate event category.",
    "event_type": "Recorded dispatcher event category. operation_failed and dispatcher controls are directly observable events.",
    "operation_id": "Referenced operation UUID; null for dispatcher-wide control events. There is no event job_id column.",
    "changes": "JSON list of field changes containing field, old_value and new_value. Embedded lifecycle timestamps can differ from event record time.",
    "meta_data": "JSON object of event-specific metadata; preserve the source spelling.",
    "operating_mode": "Observed controller operating mode, e.g. Autonomous. Not an independent safety certification.",
    "stuck_reason": "Observed reason string. Literal None means no reported obstruction and is not a missing value. ObstacleInTheWay and GoalObstructed are recorded reports.",
    "pos_x": "Measured/reported map x coordinate. Map and unit metadata are not encoded by the schema; retain source units.",
    "pos_y": "Measured/reported map y coordinate. Preserve source map frame; no geographic coordinate interpretation.",
    "pos_theta": "Reported map-frame orientation angle; units not established by Parquet metadata.",
    "velocity_x": "Reported x linear velocity in source units/frame; no derived speed accuracy claim.",
    "velocity_y": "Reported y linear velocity in source units/frame.",
    "velocity_omega": "Reported angular velocity in source units/frame.",
    "current_position_id": "Controller named-position identifier when available. Paper mapping: 135 charging, 136 warehouse, 137 kitting, 138 assembly.",
    "navigating_to_position_id": "Reported destination named-position ID; often absent when no target is reported. Do not fill without a documented rule.",
    "last_navigated_position_id": "Controller most recent named-position identifier.",
    "next_goal_timestamp": "Robot-clock timestamp associated with navigation goal; timestamp[ns, UTC]. It is not a verified arrival-time prediction or availability clock.",
    "is_robot_charging": "Reported overall charging indicator; compare with individual wheel indicators rather than assuming perfect consistency.",
    "robot_uptime": "Reported robot uptime value; no uptime-to-wall-clock calibration is supplied.",
    "diagnostics": "JSON object with statuses array; each status includes hardwareId, name, level, message and values. Repeated observations and parent/leaf statuses are not independent faults.",
    "kit_id": "Kit catalogue identifier; multiple component rows form one kit. Jobs refer to this shared catalogue.",
    "color": "Component colour category in the toy-brick kit definition.",
    "size": "Component size category in the toy-brick kit definition.",
    "quantity": "Requested integer count for that component variant; generated kit specification, not measured throughput.",
    "question_variants": "Native Arrow list of question strings; benchmark input, not operational event data.",
    "answer_type": "Benchmark answer format category.",
    "answerable": "Benchmark annotation of whether a question can be answered from available evidence.",
    "topic": "Benchmark topic annotation.",
    "difficulty": "Benchmark difficulty annotation; nullable for unanswerable questions.",
    "difficulty_components": "Native Arrow struct: sources, scope, operation, knowledge (int64 children). Benchmark annotations; nullable.",
    "gold_answer": "JSON-encoded benchmark gold value; evaluation-only, absent on unanswerable items.",
    "nl_gold_answer": "Natural-language gold answer; evaluation-only.",
    "flags": "Benchmark annotation list; evaluation-only, not robot diagnostics.",
    "notes": "Benchmark author notes; evaluation-only.",
    "unanswerable_category": "Benchmark unanswerability annotation; evaluation-only.",
    "expected_behavior": "Expected evaluator behaviour annotation; evaluation-only.",
    "expected_response": "Expected benchmark response; evaluation-only.",
    "unanswerable_reason": "Annotation explaining unavailable evidence; evaluation-only.",
    "trap_answer": "Known tempting unsupported benchmark response; evaluation-only and never operational evidence.",
}
for wheel, label in [
    ("tl", "front left"),
    ("tr", "front right"),
    ("bl", "rear left"),
    ("br", "rear right"),
]:
    COMMON[wheel + "_charge_state"] = (
        f"Reported {label} wheel state of charge, percent according to paper. Raw contains invalid values above 100; cleaned does not."
    )
    COMMON[wheel + "_charging"] = f"Reported {label} wheel charging indicator."


def render():
    s = json.load(open("reports/summary.json"))
    inv = pd.read_csv("reports/inventory.csv")
    schemas = pd.read_csv("reports/schemas.csv")
    nulls = pd.read_csv("reports/missing_values.csv")
    windows = pd.read_csv("reports/shift_windows.csv").sort_values("first_robot_record")
    dictionary = "# Data dictionary\n\nGenerated by `scripts/render_docs.py` from actual PyArrow schemas and audit reports. One schema variant per table family was observed across all release files. [reports/schemas.csv](reports/schemas.csv) records every file and column; [reports/missing_values.csv](reports/missing_values.csv) records per-file null counts. All schema fields permit nulls; actual null counts below distinguish schema allowance from observed missingness. No source values are imputed.\n\n"
    for name in [
        "kits",
        "jobs",
        "operations",
        "dispatch_events",
        "robot_state_raw",
        "robot_state_cleaned",
        "qa",
    ]:
        sc = schemas[schemas.table == name].drop_duplicates(["column", "type"])
        ns = nulls[nulls.table == name].groupby("column").nulls.sum()
        dictionary += f"## {name}\n\n{s['totals'][name]:,} actual rows. " + (
            "Final snapshot, not a change history.\n\n"
            if name in ["jobs", "operations"]
            else "\n\n"
        )
        dictionary += (
            mdtable(
                ["Field", "Actual Arrow type", "Null rows", "Meaning / interpretation"],
                [
                    (r.column, f"`{r.type}`", f"{ns[r.column]:,}", COMMON[r.column])
                    for r in sc.itertuples()
                ],
            )
            + "\n"
        )
    dictionary += "## JSON and temporal interpretation\n\nJob operations and operation dependencies are JSON strings, not native Parquet list columns. QA question variants and flags are native lists, while QA difficulty components is a struct. Parse these according to the actual schema. Every non-null JSON value in the audited columns parsed successfully.\n\nRecord created_at and lifecycle timestamp columns use microsecond UTC Arrow types; robot next_goal_timestamp uses nanosecond UTC Arrow types. Observed record timestamps often have coarser value precision than the declared type. UTC standardisation does not establish cross-clock synchronisation. Apply the inclusive QA cutoff to record availability; never use final snapshot fields as early features. See [the audit](docs/DATA_AUDIT.md) and [temporal_policy.py](scripts/temporal_policy.py).\n\nDerived `shift`, data-version keys, parsed JSON fields, lateness and incident group IDs are RELAY additions; they are not original Parquet columns. Raw and cleaned observations are linked by retained source ID. Kit rows use `(kit_id, color, size)` as a composite key. QA is an evaluation table and is excluded from operational counts.\n"
    Path("DATA_DICTIONARY.md").write_text(dictionary)
    totals = mdtable(
        ["Table", "Files", "Actual rows"],
        [(n, int((inv.table == n).sum()), f"{v:,}") for n, v in s["totals"].items()],
    )
    pivot = (
        inv[inv["shift"] != "catalog"]
        .pivot(index="shift", columns="table", values="rows")
        .reindex(windows["shift"])
    )
    shift_table = mdtable(
        ["Shift", "Jobs", "Operations", "Events", "Robot raw", "Robot cleaned"],
        [
            (
                idx,
                *[
                    f"{row[n]:,}"
                    for n in [
                        "jobs",
                        "operations",
                        "dispatch_events",
                        "robot_state_raw",
                        "robot_state_cleaned",
                    ]
                ],
            )
            for idx, row in pivot.iterrows()
        ],
    )
    failed = [r for r in json.load(open("reports/incidents.json")) if r["table"] == "operations"]
    fail_table = mdtable(
        ["Shift", "Operation UUID", "Job UUID", "Start UTC", "Finish UTC", "Elapsed s"],
        [
            (
                r["shift"],
                r["id"],
                r["job_id"],
                r["start_time"],
                r["finish_time"],
                f"{(pd.Timestamp(r['finish_time']) - pd.Timestamp(r['start_time'])).total_seconds():.2f}",
            )
            for r in failed
        ],
    )
    gaps = json.load(open("reports/lifecycle_gaps.json"))
    gap_table = mdtable(
        ["Shift", "Operation UUID", "Final snapshot outcome", "Final finish UTC"],
        [(r["shift"], r["operation_id"], r["outcome"], r["finish_time"]) for r in gaps],
    )
    ts = pd.read_csv("reports/timestamps.csv")
    cut = ts[(ts.column == "created_at") & (ts.after_cutoff > 0)]
    cut_table = mdtable(
        ["Table", "Records after reference time"],
        [(r.table, r.after_cutoff) for r in cut.itertuples()],
    )
    counts = collections.Counter()
    for v in s["shifts"].values():
        counts.update(v["events"])
    event_table = mdtable(["Event type", "Actual records"], sorted(counts.items()))
    late = pd.read_csv("reports/job_lateness.csv")
    late_count = int((late.lateness_seconds > 0).sum())
    miss = nulls.groupby(["table", "column"]).nulls.sum()
    miss_table = mdtable(
        ["Table", "Column", "Actual nulls"],
        [(a, b, f"{v:,}") for (a, b), v in miss.items() if v > 0],
    )
    episode = json.load(open("reports/stuck_episodes.json"))
    max_episode = max(episode, key=lambda x: x["observed_span_seconds"])
    audit = f"""# Phase 01 data audit

Audited release: MoRoOp 1.1.0, KTH `sng0b-6s915`. Counts and measurements below are computed from the locked archive, not copied from a dataset preview or generated by an LLM. Re-run `make reproduce` to rebuild reports and figures; `make test` validates the actual source data. Original attribution and licence terms are in [DATA_SOURCES.md](../DATA_SOURCES.md).

## Environment and source checks

The dedicated RELAY workspace began as an empty Git repository on main, with no remotes or project files. Immediate sibling repositories were inventoried read-only; none was modified. macOS ARM64 and Python 3.14.7 were available; the required analysis packages were installed into `.venv` and exact installed versions frozen in `requirements.lock.txt`. GitHub CLI authentication was verified as hajarmrifag before creation of the public repository. Connector identity TahaHL was not used for writes. See `provenance/environment.json`.

The latest KTH endpoint identified 1.1.0. Its archive's published MD5 and measured SHA-256 match the lock; all extracted files have recorded hashes. HF main and its 1.1.0 branch are different commits, and 1.1.0 is not an immutable tag. The paper describes 1.0.1; the toolkit's verified release is 1.0.0. These versions are documented separately. Source verification includes a versioned paper PDF and toolkit licence/tag metadata. Failed transfers and API rate limits are not treated as evidence of absent data.

## Complete inventory and schemas

{totals}
{shift_table}
Every Parquet file was read by PyArrow, counted from the actual decoded table, and compared with its row metadata during validation. There is one observed schema per family. Full field types, declared nullability and per-file counts are in `reports/schemas.csv` and `reports/inventory.csv`. Kits comprise 88 component rows across {pd.read_parquet(ROOT / "kits.parquet").kit_id.nunique()} distinct kits; repeated kit IDs are intentional. QA contains 200 items, 100 answerable and 100 unanswerable; its labels are not robot observations.

The paper's 140,386 robot observations correspond to raw records; cleaned records total 137,427. Their counts must not be added as if they were independent observations. The omitted 2026_07_30_evening shift is a paper-described generator-error exclusion and is not part of the downloaded archive.

## Missing values and duplicate records

{miss_table}
No full-row duplicates or duplicate source keys were found within any file. Source IDs are also unique across all shifts within each operational table family (`reports/global_keys.json`). Keys are id for all entity/event tables, and `(kit_id, color, size)` for kit components. No non-null JSON parse failures occurred in payload, operations, dependencies, changes, meta_data, diagnostics or gold_answer.

Missing job release/due timestamps occur in all 319 empty-box refill and 25 charging jobs, and in none of the 1,038 kit-supply jobs. These are job-type semantics, not 344 failed jobs. The 16 null event operation IDs are dispatcher-wide control events. Robot destination IDs can be absent when no destination is reported; raw current_position_id has 2,826 nulls. QA nulls follow the answerable/unanswerable partition and optional annotations. Literal stuck_reason `None` and termination_reason `NONE` are category strings, not nulls. Do not replace these distinct meanings with one generic missing-value label.

## Referential integrity and dependencies

All operation job_id references resolve in the corresponding shift. All non-null event operation IDs resolve. Every job's ordered operation list has matching ownership and exactly matches its operation membership. All kit references resolve. All {s["dependency_summary"]["edges"]:,} dependency edges resolve, use FINISH_TO_START and form acyclic graphs; {s["dependency_summary"]["cross_job"]} legitimately span jobs. No predecessor finish occurs after the dependent operation's final start. Rejecting every cross-job dependency would incorrectly reject valid records. The release-history fix in 1.0.1 is relevant: do not analyse dependencies using the broken 1.0.0 export.

## Timestamp semantics and irregular sampling

All created_at columns in operational tables are non-null UTC timestamps and are nondecreasing in file order. Dispatch events have {int(ts[(ts.table == "dispatch_events") & (ts.column == "created_at")].duplicate_nonnull.sum())} repeated timestamp values beyond the first occurrence; they are not duplicate records. Preserve source order for reproducibility and do not claim those ties establish a strict causal order. Job and operation final starts are no earlier than creation and finishes are no earlier than starts. Execution start/finish columns are not necessarily sorted by record creation, which is expected for independently queued work.

The source reports 1 Hz polling with storage only on change. Within-shift observed intervals range from {min(v["raw_sampling"]["gap_seconds"]["0"] for v in s["shifts"].values()):.2f} to {max(v["raw_sampling"]["gap_seconds"]["1"] for v in s["shifts"].values()):.2f} seconds in raw data. Cleaned intervals and per-shift quantiles are in `summary.json`; sampling ECDFs are in the figure below. Do not equate records with seconds, assume regular sampling, join across overnight gaps, or treat silence as a confirmed outage. No imputation, interpolation or smoothing is performed by RELAY.

The robot next_goal_timestamp uses nanosecond Arrow resolution and a robot clock; lifecycle changes retain microsecond timestamps while stored event values have different precision. Embedded lifecycle time minus event observation time varies slightly on either side of zero; the full per-shift quantiles are retained in `summary.json`. This is not a clock calibration. `/System/Clock` reports `Not synchronized` in 26 cleaned observations, and some robot goal timestamps are later than record creation. Timestamp format standardisation is not proof of clock alignment. Correlation windows require explicit uncertainty.

![Sampling intervals](../figures/02_sampling_intervals.png)

## Raw versus cleaned records

Cleaned records are an exact value-preserving subset of raw records by retained observation ID. There are no changed cleaned rows or cleaned IDs missing from raw. Curation removes 2,959 observations. Raw data includes 81 observations with at least one wheel SoC outside [0,100]; none remains in cleaned data. All 2,826 raw rows with null current_position_id are removed. These flags do not fully specify the upstream cleaning algorithm; no claim is made to reproduce all removal criteria. The observed motion columns are finite in both variants.

All 207 raw obstruction observations survive curation: 174 ObstacleInTheWay and 33 GoalObstructed. Raw and cleaned differences must not be used as anomaly labels: curation deliberately preserves technically valid disruptions. See `quality.csv`, `summary.json` and the subset validation test.

## Outcomes, dispatcher events and retries

There are 1,374 successful and 8 failed jobs. All 1,382 job states are COMPLETED, and all job termination_reason values are NONE, including failures. There are 4,807 successful and 8 failed operations; failed operations all terminate with TIMEOUT. Lifecycle COMPLETED must not be equated with successful execution.

All 4,815 operation retry_count values are zero. There is no positive recorded retry case. The 39 operation_start_denied events occur alongside 39 more start requests than started operations; this is evidence of denied requests, not evidence of execution retries. Do not invent recovered or retried incidents.

{event_table}
Successful final outcomes and event-derived completion do not reconcile perfectly. The following operations have successful final snapshots but no operation_completed or operation_failed event:

{gap_table}
Both are charging operations. Their event histories end at operation_started. The cause of the missing terminal events is unknown; the observed final state does not authorize backfilling a historical event. They are explicitly characterised by a passing known-exception test and remain an open replay-design limitation.

## Recorded timeout cases

{fail_table}
All cases are actual records with matching operation_failed events. The full source event IDs and changes are preserved in `reports/incidents.json`. Operation duration is finish_time minus start_time, measured from final snapshots; this is retrospective analysis.

The longest consecutive cleaned GoalObstructed observation run starts at {max_episode["first_observed"]} and ends at {max_episode["last_observed"]}, IDs {max_episode["first_id"]}–{max_episode["last_id"]}, during operation `{max_episode["active_operation_ids"][0]}`. Its {max_episode["observations"]} observations span {max_episode["observed_span_seconds"]:.2f} seconds, with an internal gap as large as {max_episode["max_internal_gap_seconds"]:.2f} seconds. That operation starts at 12:18:25.400 UTC and ends with TIMEOUT at 12:23:25.520 UTC. The obstruction reports temporally coincide with the failed operation; they do not independently establish a physical cause or a continuously blocked duration. Additional obstruction reports can recur after that run; the figure shows the entire selected operation window.

![Recorded timeout evidence](../figures/04_recorded_timeout.png)

`stuck_episodes.json` contains {len(episode)} consecutive runs of non-None reported reason in observed record order. A reason change ends a run; no gap threshold is imposed. These are reproducible observation groups, not 77 independently verified physical incidents. Single-observation runs have zero observed span and unknown physical duration.

A separate concrete diagnostic example is cleaned robot observation 16716 at 2026-07-27T16:36:52.500Z reporting `/Network/MQTT client`, Error, `Disconnected`. It supports a reported disconnect at that observation, not a measured network-outage interval. Named diagnostic examples and all non-Ok message frequencies are in `diagnostic_examples.json` and `diagnostics_non_ok.csv`. Parent subsystem summaries and leaf messages may describe the same condition.

## Lateness against generated deadlines

Among {len(late):,} successful jobs with both due and finish timestamps, {late_count} finish late ({late_count / len(late) * 100:.2f}%). Lateness is `finish_time - due_date`; positive means late. The median is {late.lateness_seconds.median():.3f} seconds and the maximum is {late.lateness_seconds.max():.2f} seconds. The 8 failed kit-supply jobs are excluded from this successful-completion denominator. Charging/refill jobs have no due date. These are results against generated laboratory deadlines, not warehouse service-level performance or a downtime benchmark.

![Successful job lateness](../figures/03_job_lateness.png)

## Temporal leakage and the QA reference cutoff

The dataset card fixes QA reference time at **2026-07-31T23:00:00Z**, inclusive. The archive extends to 2026-08-01T00:09:55.800Z in robot observations. Counts with created_at strictly after the reference time are:

{cut_table}
At this exact reference time, there are no jobs or operations created by the cutoff whose final finish is later than the cutoff. This does not make final snapshots generally safe for earlier replay. At arbitrary times within operations, final outcome, state, termination reason, retry count and finish fields reveal later information. Filtering only final snapshot created_at is insufficient for general historical-state queries. Derived job state requires eligible operation/event evidence and explicit uncertainty where terminal events are missing.

`temporal_policy.py` provides inclusive observation filtering and conservative creation-time feature projection, with tests against actual records at and immediately before a record timestamp. Final job-operation membership lists and dependency revisions are also excluded from creation-time features; their early availability is not established. It does not implement a full replay service. Future scheduled due dates are allowed if already specified; a future timestamp value is not automatically leakage. Reference-time tests confirm 280 future dispatch records are excluded. QA gold answers, nl_gold_answer, flags, notes, trap answers and expected responses must remain evaluation-only. No QA benchmark was run and no accuracy is reported.

## Detectability, limitations and review

[PROJECT_SCOPE.md](PROJECT_SCOPE.md) contains the incident detectability/evaluation matrix. Supported work is extraction of recorded reports, deterministic retrospective measures and evidence reconciliation. Independent physical ground truth for obstacle causes, hardware failure, outage durations and recovery is absent. A detector scored against the same diagnostic field it reads would be a circular extraction test. Eight timeouts cannot support a strong predictive reliability claim. Station workloads and due dates are generated, while robot telemetry comes from a physical testbed. No fleet behaviour, commercial Geek+ deployment, representative industrial throughput, safety-performance claim or combined CODECO result is supported.

The next implementation should remain an offline, provenance-preserving evidence/replay tool with explicit unknowns. See [ARCHITECTURE_PROPOSAL.md](ARCHITECTURE_PROPOSAL.md). Phase 01 stops at the open review-gate issue.

## Reproduction and validation

The scripts use deterministic parsing, joins, arithmetic and comparisons. `reports/inventory.csv`, `schemas.csv`, `missing_values.csv`, `timestamps.csv`, `dependencies.csv`, `summary.json`, `extended_summary.json`, `quality.csv`, `job_lateness.csv`, `incidents.json`, `stuck_episodes.json` and `lifecycle_gaps.json` are generated artefacts. `make reproduce` regenerates these and all figures. `make test` checks file integrity, all table counts, schemas and keys, JSON parsing, foreign keys, dependency order/cycles, actual timestamp chronology, physical ranges, subset preservation, failures/retries, explicit lifecycle exceptions and temporal boundaries. Test output and JUnit results are saved in `reports/`. Passing the known-exception test does not repair or dismiss the two absent terminal events.
"""
    Path("docs/DATA_AUDIT.md").write_text(audit)
    if Path("provenance/github_backlog.json").exists():
        backlog = json.load(open("provenance/github_backlog.json"))
        text = "# GitHub milestones and backlog\n\nPhase 01 and Phase 02 were approved for their defined scopes. Phase 02 PR #15 was merged with its incremental history preserved; gate #14 is closed. Phase 03 implementation is tracked below and stops at open review gate #22. Deferred work remains separate. The recorded issue definitions are in `docs/backlog.json`. `scripts/sync_backlog.py` refreshes this snapshot read-only; it does not create, rename or close issues.\n\n"
        for m in backlog["milestones"]:
            text += f"- [{m['title']}]({m['html_url']})\n"
        text += "\n" + mdtable(
            ["Issue", "Milestone", "Recorded state"],
            [
                (
                    f"[{i['number']}: {i['title']}]({i['url']})",
                    i["milestone"],
                    i["state"],
                )
                for i in backlog["issues"]
            ],
        )
        Path("docs/BACKLOG.md").write_text(text)
    print("Rendered DATA_DICTIONARY.md, docs/DATA_AUDIT.md and docs/BACKLOG.md")


if __name__ == "__main__":
    render()
