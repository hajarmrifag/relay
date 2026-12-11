"""Historical queries use only the pinned real dataset; no synthetic operational metrics."""

import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pyarrow.parquet as pq
import pytest

from relay.db import connect
from relay.errors import RelayError
from relay.models import Availability, Datum, EvidenceRef, utc_cutoff
from relay.query import HistoricalEngine, SnapshotEngine
from relay.serialization import json_default
from relay.storage import current_generation

END = "2026-08-01T00:10:00Z"
SHIFT = "2026_07_31_evening"
MISSING = [
    ("2026_07_29_morning", "5cb16259-896d-4bac-93b0-ea40080f5ef8"),
    ("2026_07_30_morning", "58eb0306-e0ba-433e-82ae-7a67d0981979"),
]


def test_real_references_membership_and_cross_job_dependencies(engine_store):
    path, _ = current_generation(engine_store)
    with connect(path / "snapshots.duckdb", read_only=True) as c:
        assert c.execute("SELECT count(*) FROM analytical.dependencies").fetchone()[0] == 3488
        cross = c.execute(
            "SELECT d.shift,d.operation_id FROM analytical.dependencies d JOIN source.operations o ON o.id=d.operation_id JOIN source.operations p ON p.id=d.predecessor_id WHERE o.job_id<>p.job_id"
        ).fetchall()
        assert len(cross) == 55
    with SnapshotEngine(engine_store) as s:
        for shift, op in cross:
            assert any(d.cross_job for d in s.dependencies(shift, op, direction="direct"))
        b = s.bundle("2026_07_27_evening", "26515ac5-cdb6-4001-aca2-5ecc89466bdf", END)
        assert b.operation.job_id == b.job.id and b.operation.id in b.job.operation_ids
        assert b.semantics == "explicit_retrospective_investigation"


def test_equal_timestamps_keep_exact_source_row_order_and_pagination(engine_store, root):
    shift = "2026_07_27_morning"
    path = next((root / shift).glob("*_dispatch_events.parquet"))
    data = pq.read_table(path).to_pandas()
    ties = data.created_at[data.created_at.duplicated(keep=False)]
    assert len(ties) > 0
    cutoff = ties.iloc[0]
    expected = data[data.created_at <= cutoff]
    with HistoricalEngine(engine_store, cutoff.to_pydatetime()) as h:
        events = h.events(shift, limit=10000).items
        assert [e.id for e in events] == expected.id.tolist()
        assert [e.evidence.source_row for e in events] == expected.index.tolist()
        first = h.events(shift, limit=2)
        second = h.events(shift, limit=2, offset=first.next_offset)
        assert first.has_more and first.next_offset == 2
        assert first.items + second.items == events[:4]
        tied = [e for e in events if e.observed_at == cutoff]
        assert len(tied) >= 2 and [e.evidence.source_row for e in tied] == sorted(
            e.evidence.source_row for e in tied
        )


def test_inclusive_cutoffs_and_timezone_equivalence(engine_store, root):
    with (
        HistoricalEngine(engine_store, "2026-07-31T23:00:00Z") as utc,
        HistoricalEngine(engine_store, "2026-08-01T07:00:00+08:00") as shanghai,
    ):
        with pytest.raises(AttributeError):
            utc.cutoff = datetime(2027, 1, 1, tzinfo=UTC)
        actual = utc.events(SHIFT, limit=10000)
        assert actual == shanghai.events(SHIFT, limit=10000)
        assert len(actual.items) == 2137 - 280
    with HistoricalEngine(engine_store, END) as all_events:
        boundary = all_events.events(SHIFT, limit=10000).items[100].observed_at
    with (
        HistoricalEngine(engine_store, boundary) as at,
        HistoricalEngine(engine_store, boundary - timedelta(microseconds=1)) as before,
    ):
        assert any(e.observed_at == boundary for e in at.events(SHIFT, limit=10000).items)
        assert all(e.observed_at < boundary for e in before.events(SHIFT, limit=10000).items)


@pytest.mark.parametrize(
    "value",
    [
        "2026-07-31T23:00:00",
        "not a time",
        "2026-07-31T23:00:00.1234567Z",
        datetime(2026, 7, 31, 23),
    ],
)
def test_invalid_or_naive_cutoffs_rejected(value):
    with pytest.raises(RelayError) as error:
        utc_cutoff(value)
    assert error.value.code == "INVALID_CUTOFF"


def test_no_final_snapshot_leak_before_observed_failure(engine_store):
    op = "26515ac5-cdb6-4001-aca2-5ecc89466bdf"
    shift = "2026_07_27_evening"
    # Snapshot finish is .290; failure observation is .300. Snapshot outcome cannot leak at .290.
    with SnapshotEngine(engine_store) as s:
        assert s.operation(shift, op).outcome == "FAILURE"
    with HistoricalEngine(engine_store, "2026-07-27T19:08:26.290Z") as h:
        data = h.operation_history(shift, op)
        assert (
            data.terminal_outcome.status == Availability.UNKNOWN
            and data.terminal_outcome.value is None
        )
        assert data.last_reported_state.value == "RUNNING"
        assert data.associated_job.status == Availability.UNAVAILABLE
        assert data.dependencies.status == Availability.UNAVAILABLE
        assert (
            not hasattr(h, "operation")
            and not hasattr(h, "investigate")
            and not hasattr(h, "execute")
        )
    with HistoricalEngine(engine_store, "2026-07-27T19:08:26.300Z") as h:
        assert h.operation_history(shift, op).terminal_outcome.value == "FAILURE"


def test_embedded_lifecycle_clock_is_not_the_availability_clock(engine_store):
    with HistoricalEngine(engine_store, "2026-07-29T14:01:38.793Z") as h:
        # Event observation .790 precedes embedded start .796211; retain the event already observed.
        history = h.operation_history(*MISSING[0])
        assert history.last_reported_state.value == "RUNNING"
        assert history.last_reported_state.observed_at == datetime(
            2026, 7, 29, 14, 1, 38, 790000, tzinfo=UTC
        )


@pytest.mark.parametrize("shift,op", MISSING)
def test_missing_terminals_remain_unknown_even_after_campaign(engine_store, shift, op):
    with HistoricalEngine(engine_store, END) as h, SnapshotEngine(engine_store) as s:
        history = h.operation_history(shift, op)
        assert len(history.events) == 3 and history.last_reported_state.value == "RUNNING"
        assert history.terminal_outcome.status == Availability.UNKNOWN
        assert history.current_physical_state.status == Availability.UNKNOWN
        assert s.operation(shift, op).outcome == "SUCCESS"
        before = HistoricalEngine(engine_store, "2026-07-27T00:00:00Z")
        with before:
            assert (
                before.operation_history(shift, op).terminal_outcome.status
                == Availability.UNAVAILABLE
            )


def test_raw_cleaned_isolation_and_exact_nanosecond_preservation(engine_store, root):
    shift = "2026_07_27_morning"
    raw = pq.read_table(next((root / shift).glob("*_robot_state_raw.parquet")))
    clean = pq.read_table(next((root / shift).glob("*_robot_state_cleaned.parquet")))
    r = raw.to_pandas()
    removed = r[~r.id.isin(clean["id"].to_pylist())].iloc[0]
    at = removed.created_at.to_pydatetime()
    with HistoricalEngine(engine_store, at) as h:
        actual = h.robots(shift, "raw", since=at).items
        assert len(actual) == 1 and actual[0].id == removed.id
        assert h.robots(shift, "cleaned", since=at).items == ()
        with pytest.raises(RelayError):
            h.robots(shift, "all")
    with HistoricalEngine(engine_store, END) as h:
        robot = h.robots(shift, "cleaned", limit=1).items[0]
        assert (
            robot.next_goal_epoch_ns.value == clean["next_goal_timestamp"].cast("int64")[0].as_py()
        )
        assert robot.destination_id.status == Availability.MISSING
        assert robot.stuck_reason == "None"


def test_availability_semantics_and_job_type_applicability(engine_store):
    with SnapshotEngine(engine_store) as s:
        op = s.operation(*MISSING[0])
        job = s.job(op.shift, op.job_id)
        assert job.due_date.status == Availability.NOT_APPLICABLE
        assert job.kit_id.status == Availability.NOT_APPLICABLE
    with pytest.raises(ValueError):
        Datum(Availability.UNKNOWN, "invented", "software unit test")
    with pytest.raises(ValueError):
        Datum(Availability.OBSERVED, None, "software unit test")


def test_evidence_roundtrip_and_tamper_rejection(engine_store):
    with HistoricalEngine(engine_store, END) as h:
        event = h.events(SHIFT, limit=1).items[0]
        record = h.evidence.resolve(event.evidence)
        assert (
            record.record["id"] == event.id
            and record.reference.file_sha256 == event.evidence.file_sha256
        )
        assert record.source_url.startswith("https://datarepository.kth.se/")
        with pytest.raises(RelayError) as err:
            h.evidence.resolve(replace(event.evidence, source_id="SOFTWARE UNIT TEST WRONG ID"))
        assert err.value.code == "EVIDENCE_ID"
        with pytest.raises(RelayError):
            h.evidence.resolve(replace(event.evidence, file_sha256="0" * 64))
        with pytest.raises(RelayError):
            h.evidence.resolve(replace(event.evidence, version="SOFTWARE UNIT TEST WRONG VERSION"))
        diagnostic = h.diagnostics(
            "2026_07_27_evening", "cleaned", name="/Network/MQTT client", level="Error"
        ).items[0]
        record = h.evidence.resolve(diagnostic.evidence)
        statuses = json.loads(record.record["diagnostics"])["statuses"]
        assert statuses[diagnostic.index]["message"] == "Disconnected"
    with HistoricalEngine(engine_store, "2026-07-31T00:00:00Z") as early:
        with pytest.raises(RelayError) as err:
            early.evidence.resolve(event.evidence)
        assert err.value.code == "FUTURE_EVIDENCE"
    with SnapshotEngine(engine_store) as s, HistoricalEngine(engine_store, END) as h:
        snapshot = s.operation("2026_07_27_evening", "26515ac5-cdb6-4001-aca2-5ecc89466bdf")
        assert s.evidence.resolve(snapshot.evidence).record["outcome"] == "FAILURE"
        with pytest.raises(RelayError) as err:
            h.evidence.resolve(snapshot.evidence)
        assert err.value.code == "EVIDENCE_SCOPE"
        for dep in s.dependencies(snapshot.shift, snapshot.id):
            assert s.evidence.resolve(dep.evidence).record["id"] == dep.operation_id


def test_qa_isolation_in_both_databases_and_evidence_interfaces(engine_store, contract):
    path, _ = current_generation(engine_store)
    for role in ["observations", "snapshots"]:
        with connect(path / (role + ".duckdb"), read_only=True) as c:
            tables = c.execute("SELECT table_name FROM information_schema.tables").fetchall()
            assert ("qa",) not in tables
            columns = {
                r[0]
                for r in c.execute("SELECT column_name FROM information_schema.columns").fetchall()
            }
            assert not columns & {
                "gold_answer",
                "nl_gold_answer",
                "trap_answer",
                "expected_response",
                "question_variants",
            }
            assert (
                c.execute(
                    "SELECT disposition FROM provenance.files WHERE table_name='qa'"
                ).fetchone()[0]
                == "excluded_qa_labels"
            )
    qa = next(f for f in contract.files if f.table == "qa")
    ref = EvidenceRef("MoRoOp", "1.1.0", "qa", None, "Q1", qa.sha256, 0, "relay-moroop-2.0.0")
    with HistoricalEngine(engine_store, END) as h, SnapshotEngine(engine_store) as s:
        for interface in [h, s]:
            with pytest.raises(RelayError) as error:
                interface.evidence.resolve(ref)
            assert error.value.code == "EVIDENCE_SCOPE"
        databases = {
            r[0] for r in h._conn.execute("SELECT database_name FROM duckdb_databases()").fetchall()
        }
        assert "snapshots" not in databases


def test_parameterisation_and_shift_boundaries(engine_store):
    with HistoricalEngine(engine_store, END) as h:
        assert h.operation_history(SHIFT, "' OR 1=1 --").events == ()
        with pytest.raises(RelayError):
            h.events("' OR 1=1 --")
        with pytest.raises(RelayError):
            h.events(SHIFT, limit=0)
        with pytest.raises(RelayError):
            h.robots(SHIFT, "raw", since="2027-01-01T00:00:00Z")
        assert all(e.evidence.shift == SHIFT for e in h.events(SHIFT, limit=10000).items)


def test_sql_investigations_and_all_findings_have_original_source_evidence(engine_store):
    expected = {
        "timeouts": 8,
        "denied_starts": 39,
        "diagnostic_conditions": 70,
        "missing_terminals": 2,
    }
    with SnapshotEngine(engine_store) as s:
        for name, count in expected.items():
            args = {"variant": "cleaned"} if name == "diagnostic_conditions" else {}
            actual = s.investigate(name, END, **args)
            assert len(actual.rows) == count
            assert json.dumps(actual, default=json_default, sort_keys=True) == json.dumps(
                s.investigate(name, END, **args), default=json_default, sort_keys=True
            )
            for finding in actual.rows:
                assert finding.evidence
                for ref in finding.evidence:
                    assert s.evidence.resolve(ref).reference == ref
        timeouts = s.investigate("timeouts", END)
        assert all(f.values["retry_count"] == 0 for f in timeouts.rows)
        denied = s.investigate("denied_starts", END)
        assert any(f.values["reported_start_request_retry_count"] > 0 for f in denied.rows)
        assert {f.values["operation_id"] for f in s.investigate("missing_terminals", END).rows} == {
            op for _, op in MISSING
        }
