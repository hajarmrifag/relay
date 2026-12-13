"""Historical knowledge DTOs: no retrospective snapshot or QA fields."""

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Generic, TypeVar

from ..models import Availability, DiagnosticObservation, EvidenceRef, Variant

T = TypeVar("T")
REDUCER_VERSION = "relay-replay-1"


@dataclass(frozen=True)
class Reported(Generic[T]):
    status: Availability
    value: T | None
    reason: str
    observed_at: datetime | None = None
    evidence: tuple[EvidenceRef, ...] = ()


@dataclass(frozen=True)
class OperationState:
    id: str
    first_observed_at: datetime
    lifecycle: Reported[str]
    outcome: Reported[str]
    evidence: tuple[EvidenceRef, ...]
    denied_start_count: int = 0
    denied_start_evidence: tuple[EvidenceRef, ...] = ()
    last_reported_request_retry_count: Reported[int] = Reported(
        Availability.UNAVAILABLE, None, "no_denied_start_metadata_observed"
    )


@dataclass(frozen=True)
class ReplayNotice:
    code: str
    event_id: str
    operation_id: str | None
    detail: str
    evidence: tuple[EvidenceRef, ...]


@dataclass(frozen=True)
class DispatcherState:
    last_reported_control: Reported[str] = Reported(
        Availability.UNAVAILABLE, None, "no_dispatcher_control_observed"
    )


@dataclass(frozen=True)
class ReplayContext:
    dataset: str
    version: str
    generation: str
    fingerprint: str
    shift: str
    variant: Variant
    reducer_version: str
    telemetry_policy: str
    cross_source_order: str = "observation_time_then_dispatch_before_robot_then_source_file_row; serialization_not_proven_causal_order"


@dataclass(frozen=True)
class RecordedRobot:
    observation_id: int
    observed_at: datetime
    operating_mode: str
    state: str
    stuck_reason: str
    position: tuple[float, float, float]
    velocity: tuple[float, float, float]
    wheel_soc: tuple[int, int, int, int]
    current_position_id: int | None
    navigating_to_position_id: int | None
    last_navigated_position_id: int | None
    next_goal_epoch_ns: int | None
    is_robot_charging: bool
    wheel_charging: tuple[bool, bool, bool, bool]
    robot_uptime: float
    diagnostics: tuple[DiagnosticObservation, ...]
    evidence: EvidenceRef
    interpretation: str = (
        "last_recorded_values_only; no_interpolation_or_continuously_verified_current_state"
    )


@dataclass(frozen=True)
class ReplayFrame:
    context: ReplayContext
    cutoff: datetime
    operations: tuple[OperationState, ...]
    dispatcher: DispatcherState
    robot: RecordedRobot | None
    robot_age_seconds: float | None
    physical_state: Reported[str]
    notices: tuple[ReplayNotice, ...]
    last_dispatch_evidence: EvidenceRef | None
    semantics: str = "historical_operational_knowledge_from_admitted_observations_only"


@dataclass(frozen=True)
class TimelineEntry:
    kind: str
    observed_at: datetime
    source_order: tuple[int, str, int]
    evidence: EvidenceRef
    operation_id: str | None
    payload: Any


@dataclass(frozen=True)
class TimelinePage:
    entries: tuple[TimelineEntry, ...]
    cutoff: datetime
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None


@dataclass(frozen=True)
class PlaybackStatus:
    playing: bool
    speed: float
    cutoff: datetime
    reached_end: bool
