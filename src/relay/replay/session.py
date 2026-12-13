"""Generation-pinned, inclusive replay with source-order buffers and optional checkpoints."""

import bisect
import copy
import json
import math
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Self

from ..db import rows
from ..errors import RelayError
from ..evidence import EvidenceResolver, reference
from ..ingest import OBSERVATIONS
from ..models import (
    Availability,
    DiagnosticObservation,
    Variant,
    require_variant,
    utc_cutoff,
)
from ..query import HistoricalEngine, _Reader, bounds
from .models import (
    REDUCER_VERSION,
    DispatcherState,
    OperationState,
    PlaybackStatus,
    RecordedRobot,
    ReplayContext,
    ReplayFrame,
    ReplayNotice,
    Reported,
    TimelineEntry,
    TimelinePage,
)
from .reducer import Reducer


@dataclass(frozen=True)
class _Checkpoint:
    context: ReplayContext
    event_index: int
    operations: tuple[tuple[str, OperationState], ...]
    dispatcher: DispatcherState
    notices: tuple[ReplayNotice, ...]
    last_evidence: Any


class ReplaySession:
    def __init__(
        self,
        store: Path,
        shift: str,
        variant: Variant | str,
        *,
        access_cutoff: str | datetime | None = None,
        checkpoint_interval: int = 128,
    ) -> None:
        if type(checkpoint_interval) is not int or checkpoint_interval < 0:
            raise RelayError(
                "INVALID_CHECKPOINT_INTERVAL",
                "Checkpoint interval must be a nonnegative integer.",
                "Use 0 for the baseline or a measured positive interval.",
            )
        variant = require_variant(variant)
        self._closed = False
        self._reader = _Reader(store, "observations")
        self._store = store
        try:
            self._reader._check_shift(shift)
            manifest = self._reader._manifest
            policy = (
                "raw_archived_postprocessed_recording_not_complete_live_ingress"
                if variant == Variant.RAW
                else "upstream_retrospectively_curated_subset_not_exact_live_operator_information"
            )
            self._context = ReplayContext(
                manifest["dataset"],
                manifest["dataset_version"],
                manifest["generation"],
                manifest["fingerprint"],
                shift,
                variant,
                REDUCER_VERSION,
                policy,
            )
            self._events = tuple(
                HistoricalEngine._event(r)
                for r in rows(
                    self._reader._conn,
                    "SELECT * FROM analytical.events WHERE shift=? ORDER BY created_at,source_file,source_row",
                    [shift],
                )
            )
            self._robot_rows = rows(
                self._reader._conn,
                f"SELECT * FROM analytical.robot_{variant.value} WHERE shift=? ORDER BY created_at,source_file,source_row",
                [shift],
            )
            self._event_times = tuple(e.observed_at for e in self._events)
            self._robot_times = tuple(r["created_at"] for r in self._robot_rows)
            source_paths = {f["sha256"]: f["path"] for f in manifest["files"]}
            ordered = [
                (e.observed_at, 0, source_paths[e.evidence.file_sha256], e.evidence.source_row, i)
                for i, e in enumerate(self._events)
            ]
            ordered.extend(
                (r["created_at"], 1, r["source_file"], r["source_row"], i)
                for i, r in enumerate(self._robot_rows)
            )
            self._timeline = tuple(sorted(ordered))
            self._timeline_times = tuple(x[0] for x in self._timeline)
            self._times = tuple(sorted(set(x[0] for x in self._timeline)))
            self._recorded_end = self._times[-1]
            self._start = self._times[0] - timedelta(microseconds=1)
            self._ceiling = (
                min(utc_cutoff(access_cutoff), self._recorded_end)
                if access_cutoff is not None
                else self._recorded_end
            )
            if self._ceiling < self._start:
                raise RelayError(
                    "NO_SHIFT_EVIDENCE",
                    "Access ceiling precedes the selected recording.",
                    "Select a cutoff within the recording or a different released shift.",
                )
            self._interval = checkpoint_interval
            self._checkpoints: dict[int, _Checkpoint] = {}
            self._reducer = Reducer()
            self._event_index = 0
            self._cursor = self._start
            self._playing = False
            self._speed = 1.0
            self._save_checkpoint()
        except BaseException:
            self._reader.close()
            raise

    @property
    def context(self) -> ReplayContext:
        return self._context

    @property
    def start(self) -> datetime:
        return self._start

    @property
    def end(self) -> datetime:
        return self._ceiling

    @property
    def recorded_end(self) -> datetime:
        return self._recorded_end

    @property
    def cutoff(self) -> datetime:
        return self._cursor

    @property
    def access_cutoff(self) -> datetime:
        return self._ceiling

    @property
    def status(self) -> PlaybackStatus:
        return PlaybackStatus(self._playing, self._speed, self._cursor, self._cursor == self.end)

    @property
    def evidence(self) -> EvidenceResolver:
        self._ensure_open()
        return EvidenceResolver(
            self._reader._generation, self._reader._manifest, frozenset(OBSERVATIONS), self.cutoff
        )

    def _ensure_open(self) -> None:
        if self._closed:
            raise RelayError(
                "REPLAY_CLOSED",
                "Replay session is closed.",
                "Open a new generation-pinned session.",
            )

    def close(self) -> None:
        if not self._closed:
            self._reader.close()
            self._events = ()
            self._robot_rows.clear()
            self._timeline = ()
            self._timeline_times = ()
            self._times = ()
            self._checkpoints.clear()
            self._reducer = Reducer()
            self._closed = True

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def _save_checkpoint(self) -> None:
        r = self._reducer
        self._checkpoints[self._event_index] = _Checkpoint(
            self.context,
            self._event_index,
            tuple(r.operations.items()),
            r.dispatcher,
            tuple(r.notices),
            r.last_evidence,
        )

    def _restore(self, checkpoint: _Checkpoint) -> None:
        if checkpoint.context != self.context:
            raise RelayError(
                "CHECKPOINT_CONTEXT",
                "Checkpoint belongs to a different generation/shift/variant/reducer.",
                "Use only checkpoints produced by this session context.",
            )
        r = Reducer()
        r.operations = dict(checkpoint.operations)
        r.dispatcher = checkpoint.dispatcher
        r.notices = list(checkpoint.notices)
        r.last_evidence = checkpoint.last_evidence
        self._reducer = r
        self._event_index = checkpoint.event_index

    def _move(self, at: datetime) -> None:
        target = bisect.bisect_right(self._event_times, at)
        index = max(i for i in self._checkpoints if i <= target)
        if target < self._event_index or index > self._event_index:
            # Reuse only an already computed prefix at or before the inclusive target.
            self._restore(self._checkpoints[index])
        while self._event_index < target:
            self._reducer.apply(self._events[self._event_index])
            self._event_index += 1
            if self._interval and self._event_index % self._interval == 0:
                self._save_checkpoint()
        self._cursor = at

    def seek(self, at: str | datetime) -> ReplayFrame:
        self._ensure_open()
        target = utc_cutoff(at)
        if not self.start <= target <= self.end:
            raise RelayError(
                "REPLAY_BOUNDARY",
                "Seek is outside the selected shift/access window.",
                "Choose a timestamp within start..end; sessions never cross shifts.",
                start=self.start.isoformat(),
                end=self.end.isoformat(),
            )
        self._playing = False
        self._move(target)
        return self.frame()

    def reset(self) -> ReplayFrame:
        return self.seek(self.start)

    def pause(self) -> PlaybackStatus:
        self._ensure_open()
        self._playing = False
        return self.status

    def set_speed(self, speed: float) -> PlaybackStatus:
        self._ensure_open()
        if isinstance(speed, bool) or not math.isfinite(speed) or speed <= 0:
            raise RelayError(
                "INVALID_SPEED",
                "Playback speed must be positive and finite.",
                "Use a virtual speed multiplier such as 1, 2 or 0.5.",
            )
        self._speed = float(speed)
        return self.status

    def play(self, speed: float | None = None) -> PlaybackStatus:
        self._ensure_open()
        if speed is not None:
            self.set_speed(speed)
        self._playing = self.cutoff < self.end
        return self.status

    def advance(self, elapsed_seconds: float) -> ReplayFrame:
        self._ensure_open()
        if (
            isinstance(elapsed_seconds, bool)
            or not math.isfinite(elapsed_seconds)
            or elapsed_seconds < 0
        ):
            raise RelayError(
                "INVALID_ELAPSED",
                "Elapsed time must be finite and nonnegative.",
                "Supply elapsed real seconds to the deterministic virtual clock.",
            )
        if self._playing:
            remaining = (self.end - self.cutoff).total_seconds()
            delta = min(elapsed_seconds * self._speed, remaining)
            self._move(self.cutoff + timedelta(seconds=delta))
            if self.cutoff == self.end:
                self._playing = False
        return self.frame()

    def step_forward(self, count: int = 1) -> ReplayFrame:
        self._ensure_open()
        if type(count) is not int or count < 1:
            raise RelayError(
                "INVALID_STEP",
                "Step count must be a positive integer.",
                "One step admits an entire equal-timestamp batch.",
            )
        index = min(bisect.bisect_right(self._times, self.cutoff) + count - 1, len(self._times) - 1)
        return self.seek(min(self._times[index], self.end))

    def step_backward(self, count: int = 1) -> ReplayFrame:
        self._ensure_open()
        if type(count) is not int or count < 1:
            raise RelayError(
                "INVALID_STEP",
                "Step count must be a positive integer.",
                "One step removes an entire equal-timestamp batch.",
            )
        index = bisect.bisect_left(self._times, self.cutoff) - count
        return self.seek(self._times[index] if index >= 0 else self.start)

    def operation(self, operation_id: str) -> OperationState | None:
        self._ensure_open()
        return self._reducer.operations.get(operation_id)

    def _robot(self, index: int) -> RecordedRobot:
        r = self._robot_rows[index]
        variant = self.context.variant
        statuses = json.loads(r["diagnostics"]).get("statuses", [])
        diagnostics = tuple(
            DiagnosticObservation(
                r["id"],
                r["created_at"],
                variant,
                i,
                d.get("name", ""),
                d.get("level", ""),
                d.get("message", ""),
                d.get("hardwareId", ""),
                d.get("values", {}),
                reference(
                    r, "robot_state_" + variant.value, str(r["id"]), f"diagnostics.statuses[{i}]"
                ),
            )
            for i, d in enumerate(statuses)
        )
        return RecordedRobot(
            r["id"],
            r["created_at"],
            r["operating_mode"],
            r["state"],
            r["stuck_reason"],
            (r["pos_x"], r["pos_y"], r["pos_theta"]),
            (r["velocity_x"], r["velocity_y"], r["velocity_omega"]),
            (
                r["tl_charge_state"],
                r["tr_charge_state"],
                r["bl_charge_state"],
                r["br_charge_state"],
            ),
            r["current_position_id"],
            r["navigating_to_position_id"],
            r["last_navigated_position_id"],
            r["next_goal_epoch_ns"],
            r["is_robot_charging"],
            (r["tl_charging"], r["tr_charging"], r["bl_charging"], r["br_charging"]),
            r["robot_uptime"],
            diagnostics,
            reference(r, "robot_state_" + variant.value, str(r["id"])),
        )

    def frame(self) -> ReplayFrame:
        self._ensure_open()
        robot_index = bisect.bisect_right(self._robot_times, self.cutoff) - 1
        robot = self._robot(robot_index) if robot_index >= 0 else None
        return ReplayFrame(
            self.context,
            self.cutoff,
            tuple(self._reducer.operations.values()),
            self._reducer.dispatcher,
            robot,
            (self.cutoff - robot.observed_at).total_seconds() if robot else None,
            Reported(
                Availability.UNKNOWN,
                None,
                "last_observed_values_do_not_establish_current_physical_state",
            ),
            tuple(self._reducer.notices),
            self._reducer.last_evidence,
        )

    def timeline(
        self,
        *,
        since: str | datetime | None = None,
        until: str | datetime | None = None,
        kind: str | None = None,
        operation_id: str | None = None,
        diagnostic_subsystem: str | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> TimelinePage:
        self._ensure_open()
        bounds(limit, offset)
        lower = utc_cutoff(since) if since is not None else self.start
        upper = utc_cutoff(until) if until is not None else self.cutoff
        if not self.start <= lower <= upper <= self.cutoff:
            raise RelayError(
                "TIMELINE_BOUNDARY",
                "Timeline range is outside admitted history.",
                "Use start <= since <= until <= current cutoff.",
            )
        if kind not in (None, "dispatch", "robot"):
            raise RelayError(
                "INVALID_TIMELINE_KIND", "Unsupported observation type.", "Use dispatch or robot."
            )
        entries = []
        matched = 0
        begin = bisect.bisect_left(self._timeline_times, lower)
        finish = bisect.bisect_right(self._timeline_times, upper)
        for at, rank, source, row, index in self._timeline[begin:finish]:
            if at < lower:
                continue
            if at > upper:
                break
            this_kind = "dispatch" if rank == 0 else "robot"
            if kind is not None and this_kind != kind:
                continue
            if rank == 0:
                event = self._events[index]
                if operation_id is not None and event.operation_id.value != operation_id:
                    continue
                if diagnostic_subsystem is not None:
                    continue
                payload: Any = copy.deepcopy(event)
                evidence = event.evidence
                ident = event.operation_id.value
            else:
                if operation_id is not None:
                    continue  # no observation-side operation association is recorded
                r = self._robot_rows[index]
                if diagnostic_subsystem is not None and not any(
                    s.get("name", "").startswith(diagnostic_subsystem)
                    for s in json.loads(r["diagnostics"]).get("statuses", [])
                ):
                    continue
                payload = self._robot(index)
                evidence = payload.evidence
                ident = None
            matched += 1
            if matched <= offset:
                continue
            entries.append(
                TimelineEntry(this_kind, at, (rank, source, row), evidence, ident, payload)
            )
            if len(entries) > limit:
                break
        more = len(entries) > limit
        return TimelinePage(
            tuple(entries[:limit]),
            self.cutoff,
            limit,
            offset,
            more,
            offset + limit if more else None,
        )
