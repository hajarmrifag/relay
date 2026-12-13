"""Pure dispatch-event reduction. Events report knowledge, never physical truth."""

from dataclasses import replace

from ..models import Availability, DispatchEvent, EvidenceRef
from .models import DispatcherState, OperationState, ReplayNotice, Reported

CONTROLS = frozenset(
    "operation_dispatcher_" + x for x in ("started", "stopped", "paused", "resumed")
)
OPERATIONS = frozenset(
    "operation_" + x
    for x in ("added", "start_requested", "start_denied", "started", "completed", "failed")
)


class Reducer:
    def __init__(self) -> None:
        self.operations: dict[str, OperationState] = {}
        self.dispatcher = DispatcherState()
        self.notices: list[ReplayNotice] = []
        self.last_evidence: EvidenceRef | None = None

    def apply(self, event: DispatchEvent) -> None:
        self.last_evidence = event.evidence
        ident = event.operation_id.value
        if event.event_type in CONTROLS:
            self.dispatcher = DispatcherState(
                Reported(
                    Availability.OBSERVED,
                    event.event_type.removeprefix("operation_dispatcher_"),
                    "explicit_dispatcher_control_event",
                    event.observed_at,
                    (event.evidence,),
                )
            )
            return
        if event.event_type not in OPERATIONS:
            self.notices.append(
                ReplayNotice(
                    "unknown_event_type", event.id, ident, event.event_type, (event.evidence,)
                )
            )
            return
        if ident is None:
            self.notices.append(
                ReplayNotice(
                    "operation_reference_missing",
                    event.id,
                    None,
                    "No operation state synthesized without an identifier",
                    (event.evidence,),
                )
            )
            return
        state = self.operations.get(ident)
        if state is None:
            state = OperationState(
                ident,
                event.observed_at,
                Reported(Availability.UNKNOWN, None, "no_explicit_lifecycle_change_observed"),
                Reported(Availability.UNKNOWN, None, "no_explicit_terminal_outcome_observed"),
                (),
            )
        state = replace(state, evidence=state.evidence + (event.evidence,))
        if event.event_type == "operation_start_denied":
            retry = event.metadata.get("retry_count")
            reported = (
                Reported(
                    Availability.OBSERVED,
                    retry,
                    "reported_start_request_retry_counter_not_execution_retries",
                    event.observed_at,
                    (event.evidence,),
                )
                if type(retry) is int
                else Reported(
                    Availability.MISSING,
                    None,
                    "retry_counter_not_reported_as_integer",
                    event.observed_at,
                    (event.evidence,),
                )
            )
            state = replace(
                state,
                denied_start_count=state.denied_start_count + 1,
                denied_start_evidence=state.denied_start_evidence + (event.evidence,),
                last_reported_request_retry_count=reported,
            )
        for index, change in enumerate(event.changes):
            field = change.get("field")
            value = change.get("new_value")
            if field not in ("state", "outcome"):
                continue
            if field == "outcome" and event.event_type not in (
                "operation_completed",
                "operation_failed",
            ):
                self.notices.append(
                    ReplayNotice(
                        "outcome_without_terminal_event",
                        event.id,
                        ident,
                        "Outcome change retained as event evidence but not admitted as a terminal outcome",
                        (event.evidence,),
                    )
                )
                continue
            previous = state.lifecycle if field == "state" else state.outcome
            old = change.get("old_value")
            if (
                previous.status == Availability.OBSERVED
                and old is not None
                and old != previous.value
            ):
                self.notices.append(
                    ReplayNotice(
                        "inconsistent_" + field + "_transition",
                        event.id,
                        ident,
                        f"Previous reported {previous.value!r}; declared old value {old!r}",
                        previous.evidence + (event.evidence,),
                    )
                )
            if not isinstance(value, str):
                self.notices.append(
                    ReplayNotice(
                        "invalid_" + field + "_change",
                        event.id,
                        ident,
                        f"Change {index} has no string new value",
                        (event.evidence,),
                    )
                )
                continue
            reported_value = Reported(
                Availability.OBSERVED,
                value,
                "explicit_reported_lifecycle_change"
                if field == "state"
                else "explicit_terminal_event_outcome",
                event.observed_at,
                (event.evidence,),
            )
            state = (
                replace(state, lifecycle=reported_value)
                if field == "state"
                else replace(state, outcome=reported_value)
            )
        self.operations[ident] = state
