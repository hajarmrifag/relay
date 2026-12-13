"""Deliberately retrospective comparison; never imported by historical playback."""

from dataclasses import dataclass
from datetime import datetime

from ..db import rows
from ..evidence import reference
from ..models import Availability, EvidenceRef
from ..query import SnapshotEngine
from .session import ReplaySession


@dataclass(frozen=True)
class ReconciliationRow:
    operation_id: str
    classification: str
    last_reported_lifecycle: str | None
    recorded_terminal_outcome: str | None
    final_snapshot_outcome: str
    historical_evidence: tuple[EvidenceRef, ...]
    snapshot_evidence: EvidenceRef


@dataclass(frozen=True)
class ReconciliationReport:
    generation: str
    shift: str
    cutoff: datetime
    full_recording_horizon_reached: bool
    rows: tuple[ReconciliationRow, ...]
    counts: dict[str, int]
    semantics: str = "explicit_retrospective_reconciliation; agreement_not_independent_physical_diagnostic_accuracy"


def reconcile(session: ReplaySession) -> ReconciliationReport:
    full = session.cutoff >= session.recorded_end
    result = []
    counts: dict[str, int] = {}
    with SnapshotEngine(
        session._store, _generation=(session._reader._generation, session._reader._manifest)
    ) as snapshot:
        operations = rows(
            snapshot._conn,
            "SELECT * FROM analytical.operations WHERE shift=? ORDER BY source_file,source_row",
            [session.context.shift],
        )
        for row in operations:
            observed = session.operation(row["id"])
            outcome = (
                observed.outcome.value
                if observed is not None and observed.outcome.status == Availability.OBSERVED
                else None
            )
            if outcome is not None:
                classification = (
                    "recorded_outcome_agrees"
                    if outcome == row["outcome"]
                    else "recorded_outcome_differs"
                )
            elif full:
                classification = "end_of_recording_terminal_evidence_absent"
            elif observed is None:
                classification = "not_yet_observed_by_cutoff"
            else:
                classification = "unfinished_or_unresolved_by_cutoff"
            counts[classification] = counts.get(classification, 0) + 1
            result.append(
                ReconciliationRow(
                    row["id"],
                    classification,
                    observed.lifecycle.value if observed else None,
                    outcome,
                    row["outcome"],
                    observed.evidence if observed else (),
                    reference(row, "operations", row["id"]),
                )
            )
    return ReconciliationReport(
        session.context.generation,
        session.context.shift,
        session.cutoff,
        full,
        tuple(result),
        counts,
    )
