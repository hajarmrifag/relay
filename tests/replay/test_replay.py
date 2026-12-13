"""Actual pinned replay data; software-only mutations are explicitly labelled."""

import json
import random
from dataclasses import asdict
from datetime import timedelta

import pytest

from relay.errors import RelayError
from relay.ingest import ingest
from relay.models import Availability
from relay.replay import ReplaySession
from relay.replay.evaluation import evaluate
from relay.replay.reconciliation import reconcile

SHIFTS = [
    "2026_07_27_morning",
    "2026_07_27_evening",
    "2026_07_28_morning",
    "2026_07_28_evening",
    "2026_07_29_morning",
    "2026_07_29_evening",
    "2026_07_30_morning",
    "2026_07_31_morning",
    "2026_07_31_evening",
]


def test_all_shifts_operations_and_exact_event_boundaries(engine_store):
    result = evaluate(engine_store)
    for variant in ("raw", "cleaned"):
        total = result["totals_by_variant"][variant]
        assert total["shifts"] == 9 and total["operations"] == 4815
        assert total["dispatch_events"] == 19352 and total["terminal_observed"] == 4813
        assert total["reconciliation"] == {
            "recorded_outcome_agrees": 4813,
            "end_of_recording_terminal_evidence_absent": 2,
        }
    assert all(r["notices"] == 0 for r in result["shifts"])


@pytest.mark.parametrize("shift", SHIFTS)
@pytest.mark.parametrize("variant", ["raw", "cleaned"])
def test_seek_equals_replay_from_beginning_and_checkpoint_restore(engine_store, shift, variant):
    with (
        ReplaySession(engine_store, shift, variant, checkpoint_interval=128) as cached,
        ReplaySession(engine_store, shift, variant, checkpoint_interval=0) as baseline,
    ):
        times = list(cached._times)
        targets = [times[i] for i in range(0, len(times), max(1, len(times) // 16))] + [times[-1]]
        cached.seek(cached.end)
        random.Random(17).shuffle(targets)
        for at in targets:
            actual = cached.seek(at)
            baseline.reset()
            expected = baseline.seek(at)
            assert actual == expected
            assert actual.robot is None or actual.robot.observed_at <= actual.cutoff
            assert all(
                o.outcome.observed_at is None or o.outcome.observed_at <= actual.cutoff
                for o in actual.operations
            )


def test_forward_backward_reset_play_pause_speed_and_boundaries(engine_store):
    with ReplaySession(engine_store, SHIFTS[0], "raw", checkpoint_interval=32) as s:
        original = s.frame()
        frames = [original] + [s.step_forward() for _ in range(100)]
        for frame in reversed(frames[:-1]):
            assert s.step_backward() == frame
        assert s.reset() == original
        assert s.play(2.0).playing
        frame = s.advance(0.5)
        assert frame.cutoff == s.start + timedelta(seconds=1)
        paused = s.pause()
        assert not paused.playing
        assert s.advance(100).cutoff == paused.cutoff
        s.play(0.5)
        assert s.advance(2).cutoff == paused.cutoff + timedelta(seconds=1)
        s.play(1)
        assert s.advance(1e100).cutoff == s.end and not s.status.playing
        with pytest.raises(RelayError):
            s.seek(s.end + timedelta(microseconds=1))
        with pytest.raises(RelayError):
            s.seek(s.start - timedelta(microseconds=1))
        for invalid in [0, -1, float("nan"), float("inf"), True]:
            with pytest.raises(RelayError):
                s.set_speed(invalid)
        for invalid in [-1, float("nan"), float("inf"), True]:
            with pytest.raises(RelayError):
                s.advance(invalid)


def test_tied_dispatch_timestamps_are_one_inclusive_step(engine_store):
    with ReplaySession(engine_store, SHIFTS[0], "raw") as s:
        counts = {}
        for e in s._events:
            counts[e.observed_at] = counts.get(e.observed_at, 0) + 1
        at = next(t for t, n in counts.items() if n > 1)
        s.seek(at - timedelta(microseconds=1))
        s.step_forward()
        assert s.cutoff == at
        entries = s.timeline(since=at, kind="dispatch", limit=100).entries
        expected = [e.id for e in s._events if e.observed_at == at]
        assert [e.payload.id for e in entries] == expected
        assert [e.evidence.source_row for e in entries] == sorted(
            e.evidence.source_row for e in entries
        )


def test_all_timeouts_and_two_missing_outcomes_without_snapshot_leak(engine_store):
    from relay.query import SnapshotEngine

    with SnapshotEngine(engine_store) as snapshots:
        cases = snapshots.investigate("timeouts", "2026-08-01T00:10:00Z").rows
    for case in cases:
        shift = case.values["shift"]
        ident = case.values["operation_id"]
        at = case.values["failure_observed_at"]
        with ReplaySession(engine_store, shift, "raw", checkpoint_interval=64) as s:
            s.seek(at - timedelta(microseconds=1))
            assert s.operation(ident).outcome.value is None
            s.seek(at)
            assert s.operation(ident).outcome.value == "FAILURE"
            assert s.operation(ident).outcome.evidence[0] == case.evidence[0]
    for shift, ident in [
        ("2026_07_29_morning", "5cb16259-896d-4bac-93b0-ea40080f5ef8"),
        ("2026_07_30_morning", "58eb0306-e0ba-433e-82ae-7a67d0981979"),
    ]:
        with ReplaySession(engine_store, shift, "raw") as s:
            s.seek(s.end)
            operation = s.operation(ident)
            assert (
                operation.lifecycle.value == "RUNNING"
                and operation.outcome.status == Availability.UNKNOWN
            )
            report = reconcile(s)
            row = next(r for r in report.rows if r.operation_id == ident)
            assert (
                row.final_snapshot_outcome == "SUCCESS"
                and row.classification == "end_of_recording_terminal_evidence_absent"
            )
            s.seek(operation.first_observed_at)
            assert not reconcile(s).full_recording_horizon_reached
            assert "end_of_recording_terminal_evidence_absent" not in reconcile(s).counts


def test_raw_cleaned_isolation_age_filters_and_evidence(engine_store):
    with (
        ReplaySession(engine_store, SHIFTS[0], "raw") as raw,
        ReplaySession(engine_store, SHIFTS[0], "cleaned") as clean,
    ):
        raw_ids = {r["id"] for r in raw._robot_rows}
        clean_ids = {r["id"] for r in clean._robot_rows}
        assert len(raw_ids) == 15549 and len(clean_ids) == 15194 and clean_ids < raw_ids
        row = next(r for r in raw._robot_rows if r["id"] not in clean_ids)
        raw.seek(row["created_at"])
        clean.seek(row["created_at"])
        assert raw.frame().robot.observation_id == row["id"]
        assert clean.frame().robot is None or clean.frame().robot.observation_id != row["id"]
        assert "retrospectively_curated" in clean.frame().context.telemetry_policy
        raw.seek(raw.end)
        assert all(
            e.kind == "robot"
            for e in raw.timeline(diagnostic_subsystem="/Network", limit=10).entries
        )
        for entry in raw.timeline(kind="dispatch", limit=10).entries:
            assert raw.evidence.resolve(entry.evidence).record["id"] == entry.payload.id
        robot = raw.frame().robot
        record = raw.evidence.resolve(robot.evidence).record
        assert robot.position == (record["pos_x"], record["pos_y"], record["pos_theta"])
        assert robot.velocity == (
            record["velocity_x"],
            record["velocity_y"],
            record["velocity_omega"],
        )
        assert robot.wheel_soc == (
            record["tl_charge_state"],
            record["tr_charge_state"],
            record["bl_charge_state"],
            record["br_charge_state"],
        )
        assert raw.frame().robot_age_seconds == (raw.cutoff - robot.observed_at).total_seconds()
        with pytest.raises(RelayError):
            clean._restore(raw._checkpoints[0])


def test_generation_pinning_and_checkpoint_context(engine_store, source, contract):
    with ReplaySession(engine_store, SHIFTS[0], "raw", checkpoint_interval=32) as old:
        before = old.seek(old.end)
        previous = old.context.generation
        new = ingest(source, engine_store, contract, rebuild=True)
        assert new.generation != previous and old.seek(old.end) == before
        assert reconcile(old).generation == previous
        with ReplaySession(engine_store, SHIFTS[0], "raw", checkpoint_interval=32) as current:
            assert current.context.generation == new.generation
            with pytest.raises(RelayError):
                current._restore(old._checkpoints[0])
        with ReplaySession(engine_store, SHIFTS[1], "raw") as other:
            with pytest.raises(RelayError):
                other._restore(old._checkpoints[0])


def test_access_ceiling_future_evidence_and_no_retrospective_payload(engine_store):
    with ReplaySession(engine_store, SHIFTS[0], "raw", access_cutoff="2026-07-27T07:00:00Z") as s:
        assert s.end.isoformat() == "2026-07-27T07:00:00+00:00"
        with pytest.raises(AttributeError):
            s.access_cutoff = s.recorded_end
        with pytest.raises(RelayError):
            s.seek("2026-07-27T08:00:00Z")
        s.seek(s.end)
        ref = s.frame().robot.evidence
        s.reset()
        with pytest.raises(RelayError) as error:
            s.evidence.resolve(ref)
        assert error.value.code == "FUTURE_EVIDENCE"
        with pytest.raises(RelayError):
            s.timeline(until=s.end)
        keys = json.dumps(asdict(s.frame()), default=str)
        assert all(
            k not in keys
            for k in ["final_snapshot_outcome", "gold_answer", "job_id", "finish_time"]
        )
        assert not hasattr(s, "snapshot") and not hasattr(s, "reconcile")
    with pytest.raises(RelayError):
        s.frame()


def test_timeline_mutation_cannot_change_future_reduction(engine_store):
    with ReplaySession(engine_store, SHIFTS[0], "raw", checkpoint_interval=0) as s:
        s.seek(s.end)
        expected = s.frame()
        items = s.timeline(kind="dispatch", limit=10000).entries
        for e in items:
            if e.payload.changes:
                e.payload.changes[0]["new_value"] = "SOFTWARE_TEST_MUTATION"
                break
        s.reset()
        assert s.seek(s.end) == expected
