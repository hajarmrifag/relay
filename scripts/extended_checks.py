"""Additional lifecycle reconciliation, quality and cutoff checks over pinned data."""

import argparse
import collections
import json
from pathlib import Path

import numpy as np
import pandas as pd
from audit_data import CUTOFF, write_json


def run(root, out):
    terminal = []
    quality = []
    null_semantics = []
    diagnostic_examples = []
    source_times = []
    job_types = collections.Counter()
    for folder in sorted(root.iterdir()):
        if not folder.is_dir():
            continue
        shift = folder.name
        o = pd.read_parquet(next(folder.glob("*_operations.parquet")))
        j = pd.read_parquet(next(folder.glob("*_jobs.parquet")))
        e = pd.read_parquet(next(folder.glob("*_dispatch_events.parquet")))
        for row in o.itertuples():
            events = e[e.operation_id == row.id]
            ends = events[events.event_type.isin(["operation_completed", "operation_failed"])]
            expected = "operation_completed" if row.outcome == "SUCCESS" else "operation_failed"
            if len(ends) != 1 or (len(ends) and ends.iloc[-1].event_type != expected):
                terminal.append(
                    dict(
                        shift=shift,
                        operation_id=row.id,
                        job_id=row.job_id,
                        outcome=row.outcome,
                        start_time=row.start_time,
                        finish_time=row.finish_time,
                        terminal_events=len(ends),
                        event_types=events.event_type.tolist(),
                    )
                )
        types = j.payload.map(lambda v: json.loads(v)["job_type"])
        job_types.update(types)
        for typ, block in j.groupby(types):
            null_semantics.append(
                dict(
                    shift=shift,
                    job_type=typ,
                    rows=len(block),
                    missing_due=int(block.due_date.isna().sum()),
                    missing_release=int(block.release_date.isna().sum()),
                )
            )
        r = pd.read_parquet(next(folder.glob("*_robot_state_raw.parquet")))
        c = pd.read_parquet(next(folder.glob("*_robot_state_cleaned.parquet")))
        removed = r[~r.id.isin(c.id)]
        for name, d in [("raw", r), ("cleaned", c), ("removed", removed)]:
            soc = [
                "tl_charge_state",
                "tr_charge_state",
                "bl_charge_state",
                "br_charge_state",
            ]
            motion = [
                "pos_x",
                "pos_y",
                "pos_theta",
                "velocity_x",
                "velocity_y",
                "velocity_omega",
            ]
            quality.append(
                dict(
                    shift=shift,
                    table=name,
                    rows=len(d),
                    missing_current_position=int(d.current_position_id.isna().sum()),
                    invalid_soc_rows=int(((d[soc] < 0) | (d[soc] > 100)).any(axis=1).sum()),
                    nonfinite_motion_rows=int((~np.isfinite(d[motion])).any(axis=1).sum()),
                    zero_position_rows=int(((d.pos_x == 0) & (d.pos_y == 0)).sum()),
                    soc_min=int(d[soc].min().min()),
                    soc_max=int(d[soc].max().max()),
                    max_abs_linear_velocity=float(
                        d[["velocity_x", "velocity_y"]].abs().max().max()
                    ),
                )
            )
        for row in c.itertuples():
            for status in json.loads(row.diagnostics).get("statuses", []):
                if status["level"] != "Ok" and status["name"] in [
                    "/System/Clock",
                    "/Network/MQTT client",
                    "/Navigation/Robot Stuck",
                ]:
                    diagnostic_examples.append(
                        dict(
                            shift=shift,
                            robot_state_id=row.id,
                            created_at=row.created_at,
                            name=status["name"],
                            level=status["level"],
                            message=status["message"],
                        )
                    )
        source_times.append(
            dict(
                shift=shift,
                first_robot_record=r.created_at.min(),
                last_robot_record=r.created_at.max(),
                raw_intervals=len(r) - 1,
                cleaned_intervals=len(c) - 1,
                raw_gap_max_seconds=r.created_at.diff().dt.total_seconds().max(),
                cleaned_after_cutoff=int((c.created_at > CUTOFF).sum()),
            )
        )
    write_json(out / "lifecycle_gaps.json", terminal)
    write_json(out / "diagnostic_examples.json", diagnostic_examples)
    pd.DataFrame(quality).to_csv(out / "quality.csv", index=False)
    pd.DataFrame(null_semantics).to_csv(out / "job_null_semantics.csv", index=False)
    pd.DataFrame(source_times).to_csv(out / "shift_windows.csv", index=False)
    write_json(
        out / "extended_summary.json",
        {
            "job_types": dict(job_types),
            "missing_terminal_events": len(terminal),
            "quality_aggregates": pd.DataFrame(quality)
            .groupby("table")[
                [
                    "rows",
                    "missing_current_position",
                    "invalid_soc_rows",
                    "nonfinite_motion_rows",
                    "zero_position_rows",
                ]
            ]
            .sum()
            .to_dict("index"),
        },
    )
    global_keys = {}
    for name in ["jobs", "operations", "dispatch_events", "robot_state_raw", "robot_state_cleaned"]:
        ids = pd.concat(
            [
                pd.read_parquet(p, columns=["id"])
                for p in sorted(root.glob("*/*_" + name + ".parquet"))
            ],
            ignore_index=True,
        ).id
        global_keys[name] = {
            "rows": len(ids),
            "distinct_ids": int(ids.nunique()),
            "duplicate_ids_across_release": int(ids.duplicated().sum()),
        }
    write_json(out / "global_keys.json", global_keys)
    print("Lifecycle gaps:", len(terminal))
    print("Job types:", dict(job_types))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path(".local/datasets/moroop-1.1.0/data"))
    p.add_argument("--output", type=Path, default=Path("reports"))
    a = p.parse_args()
    run(a.data, a.output)
