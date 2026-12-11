"""Typed public results. Availability semantics never hide behind a bare null."""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Generic, TypeVar

from .errors import RelayError

T = TypeVar("T")


class Variant(StrEnum):
    RAW = "raw"
    CLEANED = "cleaned"


class Availability(StrEnum):
    OBSERVED = "observed"
    UNKNOWN = "unknown"
    MISSING = "missing"
    UNAVAILABLE = "unavailable"
    NOT_APPLICABLE = "not_applicable"


@dataclass(frozen=True)
class EvidenceRef:
    dataset: str
    version: str
    table: str
    shift: str | None
    source_id: str
    file_sha256: str
    source_row: int  # zero-based Parquet row, independent of query ordering
    transform_version: str
    fragment: str | None = None  # e.g. diagnostics.statuses[3]

    def __post_init__(self) -> None:
        if type(self.source_row) is not int or self.source_row < 0:
            raise ValueError("source_row must be a nonnegative zero-based integer")
        if len(self.file_sha256) != 64 or any(
            c not in "0123456789abcdef" for c in self.file_sha256
        ):
            raise ValueError("file_sha256 must be a lowercase SHA-256 hex digest")
        if not all(
            isinstance(v, str) and v
            for v in (
                self.dataset,
                self.version,
                self.table,
                self.source_id,
                self.transform_version,
            )
        ):
            raise ValueError("evidence identity fields must be nonempty strings")


@dataclass(frozen=True)
class Datum(Generic[T]):
    status: Availability
    value: T | None
    reason: str
    observed_at: datetime | None = None

    def __post_init__(self) -> None:
        if self.status == Availability.OBSERVED and self.value is None:
            raise ValueError("Observed values cannot be null; use missing or unknown explicitly")
        if self.status != Availability.OBSERVED and self.value is not None:
            raise ValueError("Unavailable/unknown/missing/not-applicable values must be null")
        if not self.reason:
            raise ValueError("Availability requires an explicit reason")


@dataclass(frozen=True)
class DispatchEvent:
    id: str
    observed_at: datetime
    event_type: str
    operation_id: Datum[str]
    changes: tuple[dict[str, Any], ...]
    metadata: dict[str, Any]
    evidence: EvidenceRef


@dataclass(frozen=True)
class OperationHistory:
    operation_id: str
    shift: str
    cutoff: datetime
    events: tuple[DispatchEvent, ...]
    last_reported_state: Datum[str]
    terminal_outcome: Datum[str]
    current_physical_state: Datum[str]
    associated_job: Datum[str]
    dependencies: Datum[tuple[str, ...]]


@dataclass(frozen=True)
class RobotObservation:
    id: int
    observed_at: datetime
    variant: Variant
    operating_mode: str
    state: str
    stuck_reason: str  # literal "None" is a recorded category, not a missing value
    position: tuple[float, float, float]
    velocity: tuple[float, float, float]
    wheel_soc: tuple[int, int, int, int]
    current_position_id: Datum[int]
    destination_id: Datum[int]
    next_goal_epoch_ns: Datum[int]  # preserves source nanoseconds without TIMESTAMPTZ rounding
    evidence: EvidenceRef


@dataclass(frozen=True)
class DiagnosticObservation:
    observation_id: int
    observed_at: datetime
    variant: Variant
    index: int
    name: str
    level: str
    message: str
    hardware_id: str
    values: dict[str, Any]
    evidence: EvidenceRef


@dataclass(frozen=True)
class JobSnapshot:
    id: str
    shift: str
    job_type: str
    kit_id: Datum[str]
    due_date: Datum[datetime]
    release_date: Datum[datetime]
    state: str
    outcome: str
    termination_reason: str
    start_time: datetime
    finish_time: datetime
    operation_ids: tuple[str, ...]
    evidence: EvidenceRef
    semantics: str = "retrospective_final_snapshot"


@dataclass(frozen=True)
class OperationSnapshot:
    id: str
    shift: str
    job_id: str
    goal: str
    goal_soc: Datum[int]
    priority: int
    state: str
    outcome: str
    termination_reason: str
    retry_count: int
    start_time: datetime
    finish_time: datetime
    evidence: EvidenceRef
    semantics: str = "retrospective_final_snapshot"


@dataclass(frozen=True)
class Dependency:
    id: str
    operation_id: str
    predecessor_id: str
    dependency_type: str
    declared_created_at: datetime
    cross_job: bool
    evidence: EvidenceRef
    historical_availability: str = "unavailable_no_dependency_observation_stream"


@dataclass(frozen=True)
class OperationBundle:
    operation: OperationSnapshot
    job: JobSnapshot
    dependencies: tuple[Dependency, ...]
    dispatch_history: OperationHistory
    semantics: str = "explicit_retrospective_investigation"


@dataclass(frozen=True)
class EvidenceRecord:
    reference: EvidenceRef
    source_path: str
    source_url: str
    record: dict[str, Any]
    semantics: str


@dataclass(frozen=True)
class Investigation:
    name: str
    cutoff: datetime
    semantics: str
    sql_sha256: str
    rows: tuple["Finding", ...]


@dataclass(frozen=True)
class IngestResult:
    generation: str
    fingerprint: str
    reused: bool
    counts: dict[str, int]
    source_bytes: int


def utc_cutoff(value: str | datetime) -> datetime:
    try:
        parsed = (
            datetime.fromisoformat(value.replace("Z", "+00:00"))
            if isinstance(value, str)
            else value
        )
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timezone offset required")
        # A datetime cannot represent nanosecond cutoffs. Reject rather than silently round strings.
        if isinstance(value, str):
            import re

            fraction = re.search(r"[.,](\d+)", value)
            if fraction and len(fraction[1]) > 6:
                raise ValueError("cutoffs support microseconds; finer precision is not accepted")
        return parsed.astimezone(UTC)
    except (ValueError, TypeError, AttributeError) as exc:
        raise RelayError(
            "INVALID_CUTOFF",
            "Use an explicit timezone-aware ISO 8601 cutoff.",
            "Example: 2026-07-31T23:00:00Z; equivalent offsets are accepted.",
            value=str(value),
        ) from exc


def require_variant(value: Variant | str) -> Variant:
    try:
        return Variant(value)
    except ValueError as exc:
        raise RelayError(
            "INVALID_VARIANT",
            "Select exactly one observation variant.",
            "Use raw or cleaned; these observations must not be added together.",
            value=str(value),
        ) from exc


@dataclass(frozen=True)
class Page(Generic[T]):
    items: tuple[T, ...]
    limit: int
    offset: int
    has_more: bool
    next_offset: int | None
    cutoff: datetime


@dataclass(frozen=True)
class Finding:
    values: dict[str, Any]
    evidence: tuple[EvidenceRef, ...]
