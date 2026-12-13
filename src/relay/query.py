"""Parameterised typed read interfaces with physical observation/snapshot separation."""

import hashlib
import json
from datetime import datetime
from importlib.resources import files
from pathlib import Path
from typing import Any, Self

from . import SCHEMA_VERSION
from .db import connect, rows, scalar
from .errors import RelayError
from .evidence import EvidenceResolver, reference
from .ingest import OBSERVATIONS, SNAPSHOTS
from .models import (
    Availability,
    Datum,
    Dependency,
    DiagnosticObservation,
    DispatchEvent,
    Finding,
    Investigation,
    JobSnapshot,
    OperationBundle,
    OperationHistory,
    OperationSnapshot,
    Page,
    RobotObservation,
    Variant,
    require_variant,
    utc_cutoff,
)
from .storage import current_generation, verify_generation


def bounds(limit: int, offset: int) -> None:
    if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 10_000 or offset < 0:
        raise RelayError(
            "INVALID_PAGE", "Invalid pagination parameters.", "Use limit 1..10000 and offset >= 0."
        )


def datum(
    value: Any,
    reason: str,
    *,
    absent: Availability = Availability.MISSING,
    at: datetime | None = None,
) -> Datum[Any]:
    return Datum(Availability.OBSERVED if value is not None else absent, value, reason, at)


class _Reader:
    def __init__(
        self, store: Path, role: str, *, _generation: tuple[Path, dict[str, Any]] | None = None
    ) -> None:
        self._generation, self._manifest = _generation or current_generation(store)
        if self._manifest["schema_version"] != SCHEMA_VERSION:
            raise RelayError(
                "SCHEMA_UNSUPPORTED",
                "Published database schema is not supported.",
                "Rebuild with this engine version or open with a compatible reader.",
            )
        verify_generation(self._generation, self._manifest)
        self._conn = connect(self._generation / (role + ".duckdb"), read_only=True)
        metadata = dict(self._conn.execute("SELECT key,value FROM provenance.metadata").fetchall())
        if metadata["role"] != role or metadata["fingerprint"] != self._manifest["fingerprint"]:
            self._conn.close()
            raise RelayError(
                "STORE_CORRUPT",
                "Database role or fingerprint disagrees with its generation.",
                "Rebuild the analytical generation.",
            )

    @property
    def generation(self) -> str:
        return str(self._manifest["generation"])

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def _check_shift(self, shift: str) -> None:
        if not scalar(self._conn, "SELECT count(*) FROM provenance.files WHERE shift=?", [shift]):
            raise RelayError(
                "UNKNOWN_SHIFT",
                "Shift is not in this pinned generation.",
                "Choose a released shift. No records are merged across shift boundaries.",
                shift=shift,
            )


class HistoricalEngine(_Reader):
    """No SQL escape hatch, snapshot connection, final-record query or QA-label interface."""

    def __init__(
        self,
        store: Path,
        cutoff: str | datetime,
        *,
        _generation: tuple[Path, dict[str, Any]] | None = None,
    ) -> None:
        self._cutoff = utc_cutoff(cutoff)
        super().__init__(store, "observations", _generation=_generation)
        self.evidence = EvidenceResolver(
            self._generation, self._manifest, frozenset(OBSERVATIONS), self.cutoff
        )

    @property
    def cutoff(self) -> datetime:
        """A reader's availability boundary is fixed for its lifetime."""
        return self._cutoff

    @staticmethod
    def _event(row: dict[str, Any]) -> DispatchEvent:
        absent = (
            Availability.NOT_APPLICABLE
            if row["event_type"].startswith("operation_dispatcher_")
            else Availability.MISSING
        )
        return DispatchEvent(
            row["id"],
            row["created_at"],
            row["event_type"],
            datum(
                row["operation_id"],
                "source_operation_reference"
                if row["operation_id"]
                else "dispatcher_wide_event"
                if absent == Availability.NOT_APPLICABLE
                else "source_null",
                absent=absent,
                at=row["created_at"],
            ),
            tuple(json.loads(row["changes"])),
            json.loads(row["meta_data"]),
            reference(row, "dispatch_events", row["id"]),
        )

    def events(
        self,
        shift: str,
        *,
        operation_id: str | None = None,
        event_type: str | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> Page[DispatchEvent]:
        bounds(limit, offset)
        self._check_shift(shift)
        records = rows(
            self._conn,
            "SELECT * FROM analytical.events WHERE shift=? AND created_at<=? AND (? IS NULL OR operation_id=?) AND (? IS NULL OR event_type=?) ORDER BY created_at,source_file,source_row LIMIT ? OFFSET ?",
            [
                shift,
                self.cutoff,
                operation_id,
                operation_id,
                event_type,
                event_type,
                limit + 1,
                offset,
            ],
        )
        more = len(records) > limit
        return Page(
            tuple(self._event(r) for r in records[:limit]),
            limit,
            offset,
            more,
            offset + limit if more else None,
            self.cutoff,
        )

    def operation_history(self, shift: str, operation_id: str) -> OperationHistory:
        self._check_shift(shift)
        records = rows(
            self._conn,
            "SELECT * FROM analytical.events WHERE shift=? AND operation_id=? AND created_at<=? ORDER BY created_at,source_file,source_row",
            [shift, operation_id, self.cutoff],
        )
        events = tuple(self._event(r) for r in records)
        unavailable = Availability.UNAVAILABLE if not events else Availability.UNKNOWN
        state: Datum[str] = Datum(unavailable, None, "no_eligible_state_change_observed")
        outcome: Datum[str] = Datum(unavailable, None, "no_terminal_event_observed_by_cutoff")
        for e in events:
            for change in e.changes:
                if change["field"] == "state":
                    state = datum(
                        change["new_value"], "last_explicit_dispatch_state_change", at=e.observed_at
                    )
                if (
                    e.event_type in ("operation_completed", "operation_failed")
                    and change["field"] == "outcome"
                ):
                    outcome = datum(
                        change["new_value"], "explicit_terminal_event_outcome", at=e.observed_at
                    )
        return OperationHistory(
            operation_id,
            shift,
            self.cutoff,
            events,
            state,
            outcome,
            Datum(Availability.UNKNOWN, None, "physical_state_not_established_by_dispatch_log"),
            Datum(
                Availability.UNAVAILABLE,
                None,
                "job_association_exists_only_in_retrospective_snapshot",
            ),
            Datum(Availability.UNAVAILABLE, None, "no_historical_dependency_observation_stream"),
        )

    def robots(
        self,
        shift: str,
        variant: Variant | str,
        *,
        since: str | datetime | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> Page[RobotObservation]:
        variant = require_variant(variant)
        bounds(limit, offset)
        self._check_shift(shift)
        lower = utc_cutoff(since) if since is not None else None
        if lower is not None and lower > self.cutoff:
            raise RelayError(
                "INVALID_WINDOW", "Window begins after cutoff.", "Use an inclusive since <= cutoff."
            )
        records = rows(
            self._conn,
            f"SELECT * FROM analytical.robot_{variant.value} WHERE shift=? AND created_at<=? AND (? IS NULL OR created_at>=?) ORDER BY created_at,source_file,source_row LIMIT ? OFFSET ?",
            [shift, self.cutoff, lower, lower, limit + 1, offset],
        )
        result = []
        for r in records[:limit]:
            result.append(
                RobotObservation(
                    r["id"],
                    r["created_at"],
                    variant,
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
                    datum(r["current_position_id"], "source_current_position", at=r["created_at"]),
                    datum(
                        r["navigating_to_position_id"],
                        "source_destination_or_unreported",
                        at=r["created_at"],
                    ),
                    datum(
                        r["next_goal_epoch_ns"],
                        "source_robot_clock_epoch_ns_or_null",
                        at=r["created_at"],
                    ),
                    reference(r, "robot_state_" + variant.value, str(r["id"])),
                )
            )
        more = len(records) > limit
        return Page(
            tuple(result), limit, offset, more, offset + limit if more else None, self.cutoff
        )

    def diagnostics(
        self,
        shift: str,
        variant: Variant | str,
        *,
        name: str | None = None,
        level: str | None = None,
        limit: int = 1000,
        offset: int = 0,
    ) -> Page[DiagnosticObservation]:
        variant = require_variant(variant)
        bounds(limit, offset)
        self._check_shift(shift)
        records = rows(
            self._conn,
            f"SELECT * FROM analytical.diagnostics_{variant.value} WHERE shift=? AND observed_at<=? AND (? IS NULL OR name=?) AND (? IS NULL OR level=?) ORDER BY observed_at,source_file,source_row,diagnostic_index LIMIT ? OFFSET ?",
            [shift, self.cutoff, name, name, level, level, limit + 1, offset],
        )
        result = tuple(
            DiagnosticObservation(
                r["observation_id"],
                r["observed_at"],
                variant,
                r["diagnostic_index"],
                r["name"],
                r["level"],
                r["message"],
                r["hardware_id"],
                json.loads(r["values_json"]),
                reference(
                    r,
                    "robot_state_" + variant.value,
                    str(r["observation_id"]),
                    f"diagnostics.statuses[{r['diagnostic_index']}]",
                ),
            )
            for r in records[:limit]
        )
        more = len(records) > limit
        return Page(result, limit, offset, more, offset + limit if more else None, self.cutoff)


class SnapshotEngine(_Reader):
    """Explicitly retrospective context; never available via HistoricalEngine."""

    def __init__(
        self, store: Path, *, _generation: tuple[Path, dict[str, Any]] | None = None
    ) -> None:
        super().__init__(store, "snapshots", _generation=_generation)
        self._store = store
        self.evidence = EvidenceResolver(
            self._generation, self._manifest, frozenset(SNAPSHOTS | OBSERVATIONS), None
        )
        self._conn.execute(
            "ATTACH ? AS observations (READ_ONLY)", [str(self._generation / "observations.duckdb")]
        )

    def operation(self, shift: str, operation_id: str) -> OperationSnapshot:
        records = rows(
            self._conn,
            "SELECT * FROM analytical.operations WHERE shift=? AND id=?",
            [shift, operation_id],
        )
        if not records:
            raise RelayError(
                "NOT_FOUND",
                "Operation snapshot is absent.",
                "Use an exact operation ID and released shift.",
            )
        r = records[0]
        return OperationSnapshot(
            r["id"],
            r["shift"],
            r["job_id"],
            r["goal"],
            datum(
                r["goal_soc"],
                "specified_charging_target_or_not_specified",
                absent=Availability.NOT_APPLICABLE
                if r["goal"] != "charging"
                else Availability.MISSING,
            ),
            r["priority"],
            r["state"],
            r["outcome"],
            r["termination_reason"],
            r["retry_count"],
            r["start_time"],
            r["finish_time"],
            reference(r, "operations", r["id"]),
        )

    def job(self, shift: str, job_id: str) -> JobSnapshot:
        records = rows(
            self._conn, "SELECT * FROM analytical.jobs WHERE shift=? AND id=?", [shift, job_id]
        )
        if not records:
            raise RelayError(
                "NOT_FOUND", "Job snapshot is absent.", "Use an exact job ID and released shift."
            )
        r = records[0]
        absent = (
            Availability.NOT_APPLICABLE if r["job_type"] != "kit supply" else Availability.MISSING
        )
        return JobSnapshot(
            r["id"],
            r["shift"],
            r["job_type"],
            datum(r["kit_id"], "job_type_kit_specification", absent=absent),
            datum(r["due_date"], "generated_deadline_applicability", absent=absent),
            datum(r["release_date"], "generated_release_applicability", absent=absent),
            r["state"],
            r["outcome"],
            r["termination_reason"],
            r["start_time"],
            r["finish_time"],
            tuple(json.loads(r["operations"])),
            reference(r, "jobs", r["id"]),
        )

    def dependencies(
        self, shift: str, operation_id: str, *, direction: str = "ancestors"
    ) -> tuple[Dependency, ...]:
        self.operation(shift, operation_id)
        if direction not in ("ancestors", "descendants", "direct"):
            raise RelayError(
                "INVALID_GRAPH_DIRECTION",
                "Unknown graph direction.",
                "Use ancestors, descendants or direct.",
            )
        if direction == "direct":
            selector = "SELECT ? AS id"
            parameters: list[Any] = [operation_id, shift]
        else:
            selected, joined = (
                ("predecessor_id", "operation_id")
                if direction == "ancestors"
                else ("operation_id", "predecessor_id")
            )
            selector = f"SELECT ? AS id UNION SELECT d.{selected} FROM analytical.dependencies d JOIN reached r ON d.{joined}=r.id WHERE d.shift=?"
            parameters = [operation_id, shift, shift]
        edge_key = "predecessor_id" if direction == "descendants" else "operation_id"
        sql = f"WITH RECURSIVE reached(id) AS ({selector}) SELECT d.*, o.job_id<>p.job_id AS cross_job FROM analytical.dependencies d JOIN source.operations o ON o.id=d.operation_id JOIN source.operations p ON p.id=d.predecessor_id WHERE d.{edge_key} IN (SELECT id FROM reached) AND d.shift=? ORDER BY d.source_file,d.source_row,d.dependency_index"
        records = rows(self._conn, sql, parameters)
        return tuple(
            Dependency(
                r["id"],
                r["operation_id"],
                r["predecessor_id"],
                r["dependency_type"],
                r["declared_created_at"],
                r["cross_job"],
                reference(
                    r, "operations", r["operation_id"], f"dependencies[{r['dependency_index']}]"
                ),
            )
            for r in records
        )

    def bundle(self, shift: str, operation_id: str, cutoff: str | datetime) -> OperationBundle:
        operation = self.operation(shift, operation_id)
        # Pin the same generation even if a new writer publishes during this call.
        with HistoricalEngine(
            self._store, cutoff, _generation=(self._generation, self._manifest)
        ) as history_reader:
            history = history_reader.operation_history(shift, operation_id)
        return OperationBundle(
            operation,
            self.job(shift, operation.job_id),
            self.dependencies(shift, operation_id),
            history,
        )

    def investigate(
        self, name: str, cutoff: str | datetime, *, variant: Variant | str | None = None
    ) -> Investigation:
        names = {"timeouts", "denied_starts", "diagnostic_conditions", "missing_terminals"}
        if name not in names:
            raise RelayError(
                "UNKNOWN_INVESTIGATION",
                "Only reviewed SQL investigations are executable.",
                "Choose timeouts, denied_starts, diagnostic_conditions or missing_terminals.",
                name=name,
            )
        cutoff = utc_cutoff(cutoff)
        sql = files("relay").joinpath("sql", "investigations", name + ".sql").read_text()
        if name == "diagnostic_conditions":
            if variant is None:
                raise RelayError(
                    "VARIANT_REQUIRED",
                    "Diagnostic investigation requires one variant.",
                    "Pass raw or cleaned explicitly.",
                )
            sql = sql.replace("{variant}", require_variant(variant).value)
        records = rows(self._conn, sql, [cutoff])
        findings = []
        for r in records:
            refs = []
            for prefix, table in [
                ("event", "dispatch_events"),
                ("operation", "operations"),
                ("job", "jobs"),
                (
                    "robot",
                    "robot_state_"
                    + (require_variant(variant).value if variant is not None else "cleaned"),
                ),
            ]:
                if r.get("_" + prefix + "_id") is None:
                    continue
                ref = reference(
                    {
                        "dataset_id": self._manifest["dataset"],
                        "dataset_version": self._manifest["dataset_version"],
                        "shift": r["shift"],
                        "source_sha256": r["_" + prefix + "_sha256"],
                        "source_row": r["_" + prefix + "_row"],
                        "transform_version": self._manifest["transform_version"],
                    },
                    table,
                    str(r["_" + prefix + "_id"]),
                    r.get("_fragment") if prefix == "robot" else None,
                )
                refs.append(ref)
            findings.append(
                Finding({k: v for k, v in r.items() if not k.startswith("_")}, tuple(refs))
            )
        semantics = (
            "explicit_retrospective_investigation; eligible_observations_only; snapshots_are_final"
        )
        if name == "missing_terminals":
            horizon = scalar(
                self._conn, "SELECT max(created_at) FROM observations.source.robot_state_raw"
            )
            if cutoff < horizon:
                semantics = "intermediate_cutoff_unfinished_or_unresolved; absence_is_not_a_missing_record_or_failure; snapshots_are_final"
                findings = [
                    Finding(
                        dict(f.values, history_classification="unfinished_or_unresolved_by_cutoff"),
                        f.evidence,
                    )
                    for f in findings
                ]
        return Investigation(
            name,
            cutoff,
            semantics,
            hashlib.sha256(sql.encode()).hexdigest(),
            tuple(findings),
        )
