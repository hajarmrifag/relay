"""Validate actual release data; known evidence gaps are explicit, not silently repaired."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import pytest
from audit_data import dag_cycle_count, table_name
from download_data import digest
from temporal_policy import FINAL_FIELDS, creation_features, observations_as_of

EXPECTED_TOTALS = {
    "jobs": 1382,
    "operations": 4815,
    "dispatch_events": 19352,
    "robot_state_raw": 140386,
    "robot_state_cleaned": 137427,
    "kits": 88,
    "qa": 200,
}


def test_archive_and_every_extracted_file_match_lock(root):
    lock = json.loads(Path("provenance/dataset.lock.json").read_text())
    base = root.parent
    for algorithm, expected in lock["checksums"].items():
        assert digest(base / lock["archive_name"], algorithm) == expected
    manifest = json.loads(Path("provenance/files.sha256.json").read_text())
    assert len(manifest) == 47
    assert {str(p.relative_to(base)) for p in root.rglob("*.parquet")} == {
        r["path"] for r in manifest
    }
    for r in manifest:
        path = base / r["path"]
        assert path.stat().st_size == r["bytes"]
        assert digest(path) == r["sha256"]


def test_complete_file_count_and_actual_rows(root):
    files = list(root.rglob("*.parquet"))
    assert len(files) == 47
    totals = {
        t: sum(pq.ParquetFile(p).metadata.num_rows for p in files if table_name(p) == t)
        for t in EXPECTED_TOTALS
    }
    assert totals == EXPECTED_TOTALS
    inventory = pd.read_csv("reports/inventory.csv")
    for row in inventory.itertuples():
        assert pq.read_table(root / row.path).num_rows == row.rows


@pytest.mark.parametrize("name", list(EXPECTED_TOTALS))
def test_schemas_and_unique_keys(root, name):
    schemas = []
    all_ids = []
    for p in root.rglob("*.parquet"):
        if table_name(p) != name:
            continue
        t = pq.read_table(p)
        schemas.append(t.schema.remove_metadata())
        d = t.to_pandas()
        keys = ["kit_id", "color", "size"] if name == "kits" else ["id"]
        if name != "kits":
            all_ids.extend(d.id.tolist())
        assert not d[keys].isna().any().any()
        assert not d.duplicated(keys).any()
    assert all(s.equals(schemas[0]) for s in schemas)
    if name != "kits":
        assert len(all_ids) == len(set(all_ids))


def test_relational_integrity_and_dependency_order(root):
    kits = set(pd.read_parquet(root / "kits.parquet").kit_id)
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        j = pd.read_parquet(next(folder.glob("*_jobs.parquet"))).set_index("id")
        o = pd.read_parquet(next(folder.glob("*_operations.parquet"))).set_index("id")
        e = pd.read_parquet(next(folder.glob("*_dispatch_events.parquet")))
        assert set(o.job_id) <= set(j.index)
        assert set(e.operation_id.dropna()) <= set(o.index)
        edges = []
        for ident, row in j.iterrows():
            ids = json.loads(row.operations)
            assert len(ids) == len(set(ids))
            assert set(ids) == set(o[o.job_id == ident].index)
            payload = json.loads(row.payload)
            if "kit_id" in payload:
                assert payload["kit_id"] in kits
        for ident, row in o.iterrows():
            for dep in json.loads(row.dependencies):
                pred = dep["depends_on_operation_id"]
                assert pred in o.index
                edges.append((pred, ident))
                assert dep["dependency_type"] == "FINISH_TO_START"
                assert o.at[pred, "finish_time"] <= row.start_time
        assert dag_cycle_count(edges) == 0


def test_json_fields_parse_and_qa_partition(root):
    columns = [
        "payload",
        "operations",
        "dependencies",
        "changes",
        "meta_data",
        "diagnostics",
        "gold_answer",
    ]
    for p in root.rglob("*.parquet"):
        available = set(pq.read_schema(p).names) & set(columns)
        if not available:
            continue
        d = pd.read_parquet(p, columns=sorted(available))
        for col in available:
            for value in d[col].dropna():
                json.loads(value)
    q = pd.read_parquet(root / "qa.parquet")
    assert q.answerable.value_counts().to_dict() == {True: 100, False: 100}
    assert q.loc[q.answerable, "gold_answer"].notna().all()
    assert q.loc[~q.answerable, "gold_answer"].isna().all()


def test_timestamps_and_cleaned_physical_ranges(root):
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        for name in [
            "jobs",
            "operations",
            "dispatch_events",
            "robot_state_raw",
            "robot_state_cleaned",
        ]:
            d = pd.read_parquet(next(folder.glob("*_" + name + ".parquet")))
            assert d.created_at.notna().all()
            assert str(d.created_at.dt.tz) == "UTC"
            assert d.created_at.is_monotonic_increasing
            if name in ["jobs", "operations"]:
                assert (d.start_time >= d.created_at).all()
                assert (d.finish_time >= d.start_time).all()
        c = pd.read_parquet(next(folder.glob("*_robot_state_cleaned.parquet")))
        for col in [
            "tl_charge_state",
            "tr_charge_state",
            "bl_charge_state",
            "br_charge_state",
        ]:
            assert c[col].between(0, 100).all()
        assert (
            np.isfinite(
                c[
                    [
                        "pos_x",
                        "pos_y",
                        "pos_theta",
                        "velocity_x",
                        "velocity_y",
                        "velocity_omega",
                    ]
                ]
            )
            .all()
            .all()
        )


def test_cleaned_subset_preserves_obstruction_evidence(root):
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        raw = pd.read_parquet(next(folder.glob("*_robot_state_raw.parquet"))).set_index("id")
        clean = pd.read_parquet(next(folder.glob("*_robot_state_cleaned.parquet"))).set_index("id")
        assert set(clean.index) <= set(raw.index)
        pd.testing.assert_frame_equal(raw.loc[clean.index], clean)
        assert set(raw[raw.stuck_reason != "None"].index) <= set(clean.index)


def test_failure_evidence_and_absence_of_recorded_retries(root):
    failures = []
    failed_jobs = []
    failed_events = []
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        o = pd.read_parquet(next(folder.glob("*_operations.parquet")))
        j = pd.read_parquet(next(folder.glob("*_jobs.parquet")))
        e = pd.read_parquet(next(folder.glob("*_dispatch_events.parquet")))
        assert (o.retry_count == 0).all()
        f = o[o.outcome == "FAILURE"]
        assert (f.termination_reason == "TIMEOUT").all()
        failures += list(f.id)
        failed_jobs += list(j[j.outcome == "FAILURE"].id)
        failed_events += list(e[e.event_type == "operation_failed"].operation_id)
    assert len(failures) == len(failed_jobs) == len(failed_events) == 8
    assert set(failures) == set(failed_events)


def test_known_missing_terminal_events_are_explicit(root):
    missing = set()
    for folder in root.iterdir():
        if not folder.is_dir():
            continue
        o = pd.read_parquet(next(folder.glob("*_operations.parquet")))
        e = pd.read_parquet(next(folder.glob("*_dispatch_events.parquet")))
        missing.update(
            set(o.id)
            - set(e[e.event_type.isin(["operation_completed", "operation_failed"])].operation_id)
        )
    assert missing == {
        "5cb16259-896d-4bac-93b0-ea40080f5ef8",
        "58eb0306-e0ba-433e-82ae-7a67d0981979",
    }
    assert {
        r["operation_id"] for r in json.loads(Path("reports/lifecycle_gaps.json").read_text())
    } == missing


def test_inclusive_cutoff_boundary_with_actual_record(root):
    events = pd.read_parquet(root / "2026_07_31_evening/2026_07_31_evening_dispatch_events.parquet")
    boundary = events.created_at.iloc[100]
    filtered = observations_as_of(events, boundary)
    assert (filtered.created_at <= boundary).all()
    assert (filtered.created_at == boundary).any()
    assert not (
        observations_as_of(events, boundary - pd.Timedelta(nanoseconds=1)).created_at == boundary
    ).any()
    cutoff = pd.Timestamp("2026-07-31T23:00:00Z")
    assert len(events) - len(observations_as_of(events, cutoff)) == 280
    with pytest.raises(ValueError):
        observations_as_of(events, "2026-07-31T23:00:00")


@pytest.mark.parametrize("name", ["jobs", "operations"])
def test_final_snapshot_fields_cannot_be_creation_features(root, name):
    d = pd.read_parquet(next(root.glob("*/*_" + name + ".parquet")))
    features = creation_features(d, name)
    assert not set(features.columns) & FINAL_FIELDS
    assert len(features) == len(d)
    assert (
        "dependencies" not in features.columns
    )  # final dependency revisions have not been proven immutable

    assert (
        "operations" not in features.columns
    )  # final job membership is not a proven early feature
