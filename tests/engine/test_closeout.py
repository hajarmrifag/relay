"""Targeted Phase 02 review regressions on pinned evidence, no synthetic findings."""

from dataclasses import replace

import pytest

from relay.errors import RelayError
from relay.query import HistoricalEngine, SnapshotEngine


@pytest.mark.parametrize(
    "fragment",
    [
        "",
        "diagnostics.statuses[-1]",
        "diagnostics.statuses[+1]",
        "diagnostics.statuses[1",
        "diagnostics.statuses[1]]",
        "diagnostics.statuses[1]tail",
        "diagnostics.statuses[ 1]",
        "diagnostics.statuses[01]",
        "diagnostics.statuses[1.0]",
        "diagnostics.statuses[999999]",
        "diagnostics.statuses[0:1]",
        "unsupported[0]",
        "dependencies[0]",
        "diagnostics.statuses[" + "9" * 200 + "]",
    ],
)
def test_invalid_diagnostic_fragments_are_rejected(engine_store, fragment):
    with HistoricalEngine(engine_store, "2026-08-01T00:10:00Z") as h:
        diagnostic = h.diagnostics(
            "2026_07_27_evening", "cleaned", name="/Network/MQTT client", level="Error"
        ).items[0]
        with pytest.raises(RelayError) as error:
            h.evidence.resolve(replace(diagnostic.evidence, fragment=fragment))
        assert error.value.code == "EVIDENCE_FRAGMENT"
        assert h.evidence.resolve(diagnostic.evidence).record["id"] == diagnostic.observation_id


@pytest.mark.parametrize(
    "fragment",
    ["dependencies[-1]", "dependencies[1", "dependencies[999]", "diagnostics.statuses[0]"],
)
def test_invalid_dependency_fragments_are_rejected(engine_store, fragment):
    with SnapshotEngine(engine_store) as s:
        dep = s.dependencies("2026_07_27_evening", "26515ac5-cdb6-4001-aca2-5ecc89466bdf")[0]
        with pytest.raises(RelayError) as error:
            s.evidence.resolve(replace(dep.evidence, fragment=fragment))
        assert error.value.code == "EVIDENCE_FRAGMENT"
        assert s.evidence.resolve(dep.evidence).record["id"] == dep.operation_id


def test_intermediate_unresolved_is_not_a_missing_record_or_failure(engine_store):
    with SnapshotEngine(engine_store) as s:
        intermediate = s.investigate("missing_terminals", "2026-07-27T06:00:10Z")
        assert intermediate.rows
        assert "absence_is_not_a_missing_record_or_failure" in intermediate.semantics
        assert all(
            f.values["history_classification"] == "unfinished_or_unresolved_by_cutoff"
            for f in intermediate.rows
        )
        full = s.investigate("missing_terminals", "2026-08-01T00:10:00Z")
        assert len(full.rows) == 2
        assert all(f.values["final_snapshot_outcome"] == "SUCCESS" for f in full.rows)
