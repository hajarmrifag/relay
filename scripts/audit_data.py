"""Deterministic MoRoOp audit. No imputation, inference model, or fabricated data."""

import argparse
import collections
import datetime
import json
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

CUTOFF = pd.Timestamp("2026-07-31T23:00:00Z")
TABLES = [
    "jobs",
    "operations",
    "dispatch_events",
    "robot_state_raw",
    "robot_state_cleaned",
    "kits",
    "qa",
]
JSON_COLUMNS = [
    "payload",
    "operations",
    "dependencies",
    "changes",
    "meta_data",
    "diagnostics",
    "gold_answer",
]


def serial(value):
    if isinstance(value, dict):
        return {str(k): serial(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [serial(v) for v in value]
    if hasattr(value, "tolist"):
        return serial(value.tolist())
    if value is None or pd.isna(value):
        return None
    if isinstance(value, (pd.Timestamp, datetime.datetime)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return value


def write_json(path, value):
    Path(path).write_text(
        json.dumps(serial(value), indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


def distribution(series):
    return {str(k): int(v) for k, v in series.value_counts(dropna=False).sort_index().items()}


def quantiles(s):
    s = s.dropna()
    return {str(q): float(s.quantile(q)) for q in [0, 0.5, 0.9, 0.99, 1]} if len(s) else {}


def table_name(path):
    return next(t for t in TABLES if path.stem == t or path.stem.endswith("_" + t))


def dag_cycle_count(edges):
    graph = collections.defaultdict(list)
    indegree = collections.Counter()
    for a, b in edges:
        graph[a].append(b)
        indegree[b] += 1
        indegree.setdefault(a, 0)
    queue = collections.deque(n for n, d in indegree.items() if not d)
    visited = 0
    while queue:
        n = queue.popleft()
        visited += 1
        for b in graph[n]:
            indegree[b] -= 1
            if not indegree[b]:
                queue.append(b)
    return len(indegree) - visited  # nodes left in a cyclic component or downstream


def audit(root, out):
    out.mkdir(parents=True, exist_ok=True)
    frames = {}
    inventory = []
    schema_rows = []
    null_rows = []
    ts_rows = []
    json_errors = []
    for path in sorted(root.rglob("*.parquet")):
        name = table_name(path)
        shift = path.parent.name if name not in ["kits", "qa"] else "catalog"
        table = pq.read_table(path)
        df = table.to_pandas()
        frames[(shift, name)] = df
        duplicate_rows = sum(
            v - 1
            for v in collections.Counter(
                json.dumps(serial(r), sort_keys=True) for r in table.to_pylist()
            ).values()
        )
        key = ["kit_id", "color", "size"] if name == "kits" else ["id"]
        inventory.append(
            dict(
                path=str(path.relative_to(root)),
                shift=shift,
                table=name,
                rows=len(df),
                columns=len(df.columns),
                duplicate_rows=duplicate_rows,
                duplicate_keys=int(df.duplicated(key).sum()),
            )
        )
        for field in table.schema:
            schema_rows.append(
                dict(
                    path=str(path.relative_to(root)),
                    table=name,
                    column=field.name,
                    type=str(field.type),
                    nullable=field.nullable,
                )
            )
            null_rows.append(
                dict(
                    shift=shift,
                    table=name,
                    column=field.name,
                    nulls=int(table[field.name].null_count),
                    rows=len(df),
                )
            )
            if pa.types.is_timestamp(field.type):
                s = df[field.name]
                dt = s.diff().dt.total_seconds()
                ts_rows.append(
                    dict(
                        shift=shift,
                        table=name,
                        column=field.name,
                        min=s.min(),
                        max=s.max(),
                        nulls=int(s.isna().sum()),
                        after_cutoff=int((s > CUTOFF).sum()),
                        equal_cutoff=int((s == CUTOFF).sum()),
                        nonmonotonic_steps=int((dt < 0).sum()),
                        duplicate_nonnull=int(s.dropna().duplicated().sum()),
                    )
                )
        for col in set(JSON_COLUMNS) & set(df.columns):
            for idx, value in df[col].dropna().items():
                try:
                    json.loads(value)
                except Exception as e:
                    json_errors.append(
                        dict(
                            shift=shift,
                            table=name,
                            column=col,
                            id=str(df.at[idx, "id"]),
                            error=str(e),
                        )
                    )
    pd.DataFrame(inventory).to_csv(out / "inventory.csv", index=False)
    pd.DataFrame(schema_rows).to_csv(out / "schemas.csv", index=False)
    pd.DataFrame(null_rows).to_csv(out / "missing_values.csv", index=False)
    pd.DataFrame(ts_rows).to_csv(out / "timestamps.csv", index=False)
    summary = {
        "cutoff": CUTOFF.isoformat(),
        "totals": {n: sum(r["rows"] for r in inventory if r["table"] == n) for n in TABLES},
        "parquet_files": len(inventory),
        "json_parse_errors": json_errors,
        "shifts": {},
        "schema_variants": {},
    }
    for name in TABLES:
        variants = {
            tuple(
                (str(c), str(t))
                for c, t in zip(
                    d.columns,
                    pq.read_schema(
                        next(
                            p
                            for p in root.rglob("*.parquet")
                            if table_name(p) == name and (p.parent.name == s or s == "catalog")
                        )
                    ).types,
                )
            )
            for (s, n), d in frames.items()
            if n == name
        }
        summary["schema_variants"][name] = len(variants)
    incident_rows = []
    episodes = []
    diagnostic_rows = []
    fk = []
    deps = []
    late = []
    for shift in sorted({s for s, n in frames if s != "catalog"}):
        j, o, e, r, c = [frames[(shift, n)] for n in TABLES[:5]]
        om = o.set_index("id")
        edges = []
        sj = {
            "jobs_outcome": distribution(j.outcome),
            "jobs_state": distribution(j.state),
            "jobs_termination_reason": distribution(j.termination_reason),
            "operations_outcome": distribution(o.outcome),
            "operations_state": distribution(o.state),
            "operations_termination_reason": distribution(o.termination_reason),
            "retry_count": distribution(o.retry_count),
            "events": distribution(e.event_type),
            "raw_stuck_reason": distribution(r.stuck_reason),
            "cleaned_stuck_reason": distribution(c.stuck_reason),
            "raw_states": distribution(r.state),
            "cleaned_states": distribution(c.state),
            "removed_robot_rows": len(r) - len(c),
            "time_checks": {},
            "cutoff": {},
        }
        for name, d in [("jobs", j), ("operations", o)]:
            sj["cutoff"][name] = {
                "created_after": int((d.created_at > CUTOFF).sum()),
                "finish_after": int((d.finish_time > CUTOFF).sum()),
                "created_by_cutoff_finished_after": int(
                    ((d.created_at <= CUTOFF) & (d.finish_time > CUTOFF)).sum()
                ),
            }
            sj["time_checks"][name] = {
                "finish_before_start": int((d.finish_time < d.start_time).sum()),
                "start_before_created": int((d.start_time < d.created_at).sum()),
                "completed_missing_finish": int(
                    ((d.state == "COMPLETED") & d.finish_time.isna()).sum()
                ),
            }
        sj["cutoff"]["dispatch_events"] = {"created_after": int((e.created_at > CUTOFF).sum())}
        sj["cutoff"]["robot_state_raw"] = {"created_after": int((r.created_at > CUTOFF).sum())}
        for label, a, b in [
            ("operation_job", set(o.job_id), set(j.id)),
            ("event_operation", set(e.operation_id.dropna()), set(o.id)),
        ]:
            fk.append(
                dict(
                    shift=shift,
                    relationship=label,
                    missing_count=len(a - b),
                    missing_ids=sorted(a - b),
                )
            )
        for row in j.itertuples():
            ids = json.loads(row.operations)
            for ident in ids:
                if ident not in om.index or om.at[ident, "job_id"] != row.id:
                    fk.append(
                        dict(
                            shift=shift,
                            relationship="job_operation_list",
                            missing_count=1,
                            job_id=row.id,
                            operation_id=ident,
                        )
                    )
            actual = set(o.loc[o.job_id == row.id, "id"])
            if set(ids) != actual or len(ids) != len(set(ids)):
                fk.append(
                    dict(
                        shift=shift,
                        relationship="job_operation_set_or_duplicates",
                        missing_count=1,
                        job_id=row.id,
                    )
                )
            payload = json.loads(row.payload)
            if "kit_id" in payload and payload["kit_id"] not in set(
                frames[("catalog", "kits")].kit_id
            ):
                fk.append(
                    dict(
                        shift=shift,
                        relationship="job_kit",
                        missing_count=1,
                        job_id=row.id,
                    )
                )
        for row in o.itertuples():
            for dependency in json.loads(row.dependencies):
                pred = dependency["depends_on_operation_id"]
                edges.append((pred, row.id))
                typ = dependency["dependency_type"]
                record = dict(
                    shift=shift,
                    operation_id=row.id,
                    predecessor=pred,
                    type=typ,
                    missing=pred not in om.index,
                )
                if pred in om.index:
                    record.update(
                        cross_job=om.at[pred, "job_id"] != row.job_id,
                        finish_to_start_violation=bool(
                            typ == "FINISH_TO_START"
                            and pd.notna(row.start_time)
                            and pd.notna(om.at[pred, "finish_time"])
                            and row.start_time < om.at[pred, "finish_time"]
                        ),
                    )
                deps.append(record)
        sj["dependency_cycle_or_downstream_nodes"] = dag_cycle_count(edges)
        # Compare each cleaned record to its raw record without imputation.
        raw_rows = {
            v["id"]: v
            for v in pq.read_table(
                next(root.glob(shift + "/*_robot_state_raw.parquet"))
            ).to_pylist()
        }
        clean_rows = pq.read_table(
            next(root.glob(shift + "/*_robot_state_cleaned.parquet"))
        ).to_pylist()
        sj["cleaned_missing_raw_ids"] = sum(v["id"] not in raw_rows for v in clean_rows)
        sj["cleaned_changed_rows"] = sum(
            serial(v) != serial(raw_rows.get(v["id"])) for v in clean_rows
        )
        removed = r[~r.id.isin(c.id)]
        sj["removed_stuck_reason"] = distribution(removed.stuck_reason)
        for name, d in [("raw", r), ("cleaned", c)]:
            d = d.sort_values(["created_at", "id"])
            gap = d.created_at.diff().dt.total_seconds()
            sj[name + "_sampling"] = {
                "intervals": len(gap.dropna()),
                "gap_seconds": quantiles(gap),
                "greater_than_1s": int((gap > 1).sum()),
                "greater_than_5s": int((gap > 5).sum()),
                "nonpositive": int((gap <= 0).sum()),
                "uptime_decreases": int((d.robot_uptime.diff() < 0).sum()),
                "next_goal_after_recorded": int((d.next_goal_timestamp > d.created_at).sum()),
                "charge_range": {
                    col: {
                        "min": int(d[col].min()),
                        "max": int(d[col].max()),
                        "outside_0_100": int(((d[col] < 0) | (d[col] > 100)).sum()),
                    }
                    for col in [
                        "tl_charge_state",
                        "tr_charge_state",
                        "bl_charge_state",
                        "br_charge_state",
                    ]
                },
            }
            counts = collections.Counter()
            diag_obs = collections.Counter()
            for value in d.diagnostics.dropna():
                statuses = json.loads(value).get("statuses", [])
                seen = set()
                for st in statuses:
                    key = (st.get("name"), st.get("level"), st.get("message"))
                    counts[key] += 1
                    seen.add(key)
                diag_obs.update(seen)
            for key, count in counts.items():
                if key[1] != "Ok":
                    diagnostic_rows.append(
                        dict(
                            shift=shift,
                            table=name,
                            name=key[0],
                            level=key[1],
                            message=key[2],
                            status_count=count,
                            observation_count=diag_obs[key],
                        )
                    )
        sorted_c = c.sort_values(["created_at", "id"]).reset_index(drop=True)
        active = sorted_c.stuck_reason.notna() & ~sorted_c.stuck_reason.isin(["None", "NONE", ""])
        groups = (sorted_c.stuck_reason.ne(sorted_c.stuck_reason.shift())).cumsum()
        for _, block in sorted_c[active].groupby(groups[active]):
            first, last = block.iloc[0], block.iloc[-1]
            running = o[(o.start_time <= first.created_at) & (o.finish_time >= first.created_at)]
            episodes.append(
                dict(
                    shift=shift,
                    reason=first.stuck_reason,
                    first_id=int(first.id),
                    last_id=int(last.id),
                    first_observed=first.created_at,
                    last_observed=last.created_at,
                    observations=len(block),
                    observed_span_seconds=(last.created_at - first.created_at).total_seconds(),
                    max_internal_gap_seconds=block.created_at.diff().dt.total_seconds().max(),
                    active_operation_ids=running.id.tolist(),
                )
            )
        for name, d in [("jobs", j), ("operations", o)]:
            abnormal = (d.outcome != "SUCCESS") | (d.termination_reason != "NONE")
            if "retry_count" in d:
                abnormal |= d.retry_count > 0
            for row in d[abnormal].to_dict("records"):
                incident_rows.append(
                    dict(
                        shift=shift,
                        table=name,
                        **{
                            k: row[k]
                            for k in [
                                "id",
                                "state",
                                "outcome",
                                "termination_reason",
                                "start_time",
                                "finish_time",
                            ]
                        },
                        **(
                            {"retry_count": row["retry_count"], "job_id": row["job_id"]}
                            if name == "operations"
                            else {}
                        ),
                    )
                )
        for row in e[
            ~e.event_type.isin(
                [
                    "operation_added",
                    "operation_start_requested",
                    "operation_started",
                    "operation_completed",
                    "operation_dispatcher_resumed",
                ]
            )
        ].to_dict("records"):
            incident_rows.append(dict(shift=shift, table="dispatch_events", **row))
        valid = j[(j.outcome == "SUCCESS") & j.due_date.notna() & j.finish_time.notna()]
        lateness = (valid.finish_time - valid.due_date).dt.total_seconds()
        sj["successful_jobs_with_due_date"] = len(valid)
        sj["late_successful_jobs"] = int((lateness > 0).sum())
        sj["lateness_seconds"] = quantiles(lateness)
        for row in valid.assign(lateness_seconds=lateness).to_dict("records"):
            late.append(
                dict(
                    shift=shift,
                    id=row["id"],
                    due_date=row["due_date"],
                    finish_time=row["finish_time"],
                    lateness_seconds=row["lateness_seconds"],
                )
            )
        sj["dispatcher_null_operation_ids"] = distribution(
            e.loc[e.operation_id.isna(), "event_type"]
        )
        # Lifecycle timestamp comparison: events are storage timestamps; JSON changes retain higher precision.
        offsets = []
        for row in e.itertuples():
            for change in json.loads(row.changes):
                if change["field"] in ["start_time", "finish_time"] and change.get("new_value"):
                    offsets.append(
                        (pd.Timestamp(change["new_value"]) - row.created_at).total_seconds()
                    )
        sj["embedded_lifecycle_time_minus_event_seconds"] = quantiles(
            pd.Series(offsets, dtype=float)
        )
        summary["shifts"][shift] = sj
    summary["referential_integrity"] = fk
    summary["dependency_summary"] = {
        "edges": len(deps),
        "missing": sum(d["missing"] for d in deps),
        "cross_job": sum(d.get("cross_job", False) for d in deps),
        "finish_to_start_violations": sum(d.get("finish_to_start_violation", False) for d in deps),
        "types": dict(collections.Counter(d["type"] for d in deps)),
    }
    qa = frames[("catalog", "qa")]
    summary["qa"] = {
        col: distribution(qa[col])
        for col in [
            "answerable",
            "answer_type",
            "topic",
            "difficulty",
            "unanswerable_category",
        ]
    }
    summary["qa"]["variants"] = sum(len(v) for v in qa.question_variants)
    summary["qa"]["duplicate_question_variants"] = sum(
        n - 1
        for n in collections.Counter(
            s for variants in qa.question_variants for s in variants
        ).values()
    )
    write_json(out / "summary.json", summary)
    write_json(out / "incidents.json", incident_rows)
    write_json(out / "stuck_episodes.json", episodes)
    pd.DataFrame(diagnostic_rows).to_csv(out / "diagnostics_non_ok.csv", index=False)
    pd.DataFrame(deps).to_csv(out / "dependencies.csv", index=False)
    pd.DataFrame(late).to_csv(out / "job_lateness.csv", index=False)
    print(
        json.dumps(
            {
                "totals": summary["totals"],
                "files": len(inventory),
                "json_parse_errors": len(json_errors),
                "fk_missing": sum(d["missing_count"] for d in fk),
                "dependencies": summary["dependency_summary"],
                "incident_evidence_rows": len(incident_rows),
                "stuck_episodes": len(episodes),
            },
            indent=2,
        )
    )
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path(".local/datasets/moroop-1.1.0/data"))
    p.add_argument("--output", type=Path, default=Path("reports"))
    a = p.parse_args()
    audit(a.data, a.output)
