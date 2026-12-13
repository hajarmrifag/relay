"""Real-data evaluation. Reconciliation agreement is not physical diagnostic accuracy."""

import itertools
from datetime import timedelta
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from ..models import Availability, Variant
from ..storage import current_generation
from .reconciliation import reconcile
from .session import ReplaySession


def evaluate(store: Path) -> dict[str, Any]:
    _, manifest = current_generation(store)
    shifts = sorted({f["shift"] for f in manifest["files"] if f["shift"] is not None})
    results = []
    for variant in Variant:
        for shift in shifts:
            with ReplaySession(store, shift, variant, checkpoint_interval=128) as session:
                lifecycle: dict[str, str] = {}
                outcome: dict[str, str] = {}
                checks = 0
                terminals = 0
                # Independent explicit-field oracle, not final snapshot values.
                for at, group in itertools.groupby(session._events, key=lambda e: e.observed_at):
                    events = tuple(group)
                    session.seek(at - timedelta(microseconds=1))
                    for event in events:
                        ident = event.operation_id.value
                        if ident is not None:
                            before = session.operation(ident)
                            assert (before.outcome.value if before else None) == outcome.get(ident)
                    session.seek(at)
                    for event in events:
                        ident = event.operation_id.value
                        if ident is None:
                            continue
                        for change in event.changes:
                            if change["field"] == "state" and isinstance(change["new_value"], str):
                                lifecycle[ident] = change["new_value"]
                            if change["field"] == "outcome" and event.event_type in (
                                "operation_completed",
                                "operation_failed",
                            ):
                                outcome[ident] = change["new_value"]
                                terminals += 1
                    # Compare only after reducing the complete inclusive timestamp batch.
                    for ident in dict.fromkeys(
                        e.operation_id.value for e in events if e.operation_id.value is not None
                    ):
                        actual = session.operation(ident)
                        assert actual is not None
                        assert actual.lifecycle.value == lifecycle.get(ident)
                        assert actual.outcome.value == outcome.get(ident)
                        if ident in outcome:
                            assert actual.outcome.status == Availability.OBSERVED
                        checks += 1
                file = next(
                    f
                    for f in manifest["files"]
                    if f["table"] == "dispatch_events" and f["shift"] == shift
                )
                original = pq.read_table(
                    session._reader._generation / "sources" / file["path"]
                ).to_pylist()
                for event in session._events:
                    ref = event.evidence
                    record = original[ref.source_row]
                    assert (
                        record["id"] == ref.source_id and record["created_at"] == event.observed_at
                    )
                    assert ref.file_sha256 == file["sha256"]
                session.seek(session.end)
                frame = session.frame()
                report = reconcile(session)
                assert sum(report.counts.values()) == len(report.rows) == len(frame.operations)
                results.append(
                    {
                        "shift": shift,
                        "variant": variant.value,
                        "operations": len(report.rows),
                        "dispatch_events": len(session._events),
                        "robot_observations": len(session._robot_rows),
                        "event_boundary_checks": checks,
                        "terminal_boundary_checks": terminals,
                        "dispatch_source_rows_checked": len(original),
                        "reconciliation": report.counts,
                        "notices": len(frame.notices),
                        "unknown_terminal_operation_ids": [
                            r.operation_id
                            for r in report.rows
                            if r.recorded_terminal_outcome is None
                        ],
                    }
                )
    totals = {}
    for variant in Variant:
        selected = [r for r in results if r["variant"] == variant.value]
        counts: dict[str, int] = {}
        for row in selected:
            for key, value in row["reconciliation"].items():
                counts[key] = counts.get(key, 0) + value
        totals[variant.value] = {
            "shifts": len(selected),
            "operations": sum(r["operations"] for r in selected),
            "dispatch_events": sum(r["dispatch_events"] for r in selected),
            "terminal_observed": sum(r["terminal_boundary_checks"] for r in selected),
            "terminal_coverage_fraction": sum(r["terminal_boundary_checks"] for r in selected)
            / sum(r["operations"] for r in selected),
            "reconciliation": counts,
        }
    return {
        "dataset": manifest["dataset"],
        "version": manifest["dataset_version"],
        "generation": manifest["generation"],
        "fingerprint": manifest["fingerprint"],
        "semantics": "same_campaign_evaluated_per_variant; do_not_add_variants; agreement_not_diagnostic_accuracy",
        "totals_by_variant": totals,
        "shifts": results,
    }
