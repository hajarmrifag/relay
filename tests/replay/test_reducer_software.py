"""Controlled artificial software fixtures ONLY; never used by real-data reports."""

from datetime import UTC, datetime

from relay.models import Availability, Datum, DispatchEvent, EvidenceRef
from relay.replay.reducer import Reducer


def software_event(kind, changes=(), operation="SOFTWARE_TEST_OPERATION"):
    at = datetime(2026, 1, 1, tzinfo=UTC)
    ref = EvidenceRef(
        "SOFTWARE_UNIT_FIXTURE",
        "fixture",
        "dispatch_events",
        "SOFTWARE_TEST_SHIFT",
        "SOFTWARE_TEST_EVENT",
        "0" * 64,
        0,
        "software-test-only",
    )
    return DispatchEvent(
        ref.source_id,
        at,
        kind,
        Datum(
            Availability.OBSERVED if operation else Availability.MISSING,
            operation,
            "controlled_software_fixture",
        ),
        tuple(changes),
        {},
        ref,
    )


def test_unknown_event_and_missing_reference_are_explicit_notices():
    r = Reducer()
    r.apply(
        software_event("SOFTWARE_UNKNOWN_EVENT", ({"field": "outcome", "new_value": "SUCCESS"},))
    )
    assert not r.operations and r.notices[0].code == "unknown_event_type"
    r.apply(software_event("operation_started", operation=None))
    assert not r.operations and r.notices[-1].code == "operation_reference_missing"


def test_inconsistent_transition_is_reported_without_hiding_observation():
    r = Reducer()
    r.apply(
        software_event(
            "operation_started",
            ({"field": "state", "old_value": "QUEUED", "new_value": "RUNNING"},),
        )
    )
    r.apply(
        software_event(
            "operation_completed",
            (
                {"field": "state", "old_value": "SOFTWARE_WRONG_PRIOR", "new_value": "COMPLETED"},
                {"field": "outcome", "old_value": "NONE", "new_value": "SUCCESS"},
            ),
        )
    )
    assert r.notices[-1].code == "inconsistent_state_transition"
    assert r.operations["SOFTWARE_TEST_OPERATION"].outcome.value == "SUCCESS"
    assert r.notices[-1].evidence


def test_nonterminal_outcome_is_not_a_terminal_fact():
    r = Reducer()
    r.apply(
        software_event("operation_start_requested", ({"field": "outcome", "new_value": "SUCCESS"},))
    )
    assert r.operations["SOFTWARE_TEST_OPERATION"].outcome.value is None
    assert r.notices[-1].code == "outcome_without_terminal_event"


def test_software_dispatcher_controls_do_not_create_robot_or_operation_state():
    reducer = Reducer()
    for control in ("started", "paused", "resumed", "stopped"):
        event = software_event("operation_dispatcher_" + control, operation=None)
        reducer.apply(event)
        report = reducer.dispatcher.last_reported_control
        assert report.value == control and report.status == Availability.OBSERVED
        assert report.evidence == (event.evidence,) and report.observed_at == event.observed_at
        assert not reducer.operations and not reducer.notices
