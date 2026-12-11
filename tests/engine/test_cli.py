"""Software interface tests; malformed inputs are never operational findings."""

import json

from relay.cli import main


def test_cli_naive_cutoff_is_structured_and_actionable(engine_store, capsys):
    result = main(
        [
            "history",
            "--store",
            str(engine_store),
            "--shift",
            "2026_07_27_morning",
            "--operation",
            "software-invalid-input",
            "--cutoff",
            "2026-07-31T23:00:00",
        ]
    )
    captured = capsys.readouterr()
    assert result == 2 and not captured.out
    error = json.loads(captured.err)["error"]
    assert error["code"] == "INVALID_CUTOFF" and error["hint"]


def test_cli_missing_archive_logs_failure_without_publishing(tmp_path, capsys):
    result = main(
        [
            "ingest",
            "--source",
            str(tmp_path / "software-missing-source"),
            "--store",
            str(tmp_path / "store"),
        ]
    )
    captured = capsys.readouterr()
    messages = [json.loads(line) for line in captured.err.splitlines()]
    assert result == 2 and not captured.out
    assert messages[0]["event"] == "ingest_started"
    assert messages[-1]["error"]["code"] == "ARCHIVE_MISSING"
    assert not (tmp_path / "store" / "current.json").exists()


def test_cli_historical_results_carry_availability_and_pagination(engine_store, capsys):
    result = main(
        [
            "events",
            "--store",
            str(engine_store),
            "--shift",
            "2026_07_27_morning",
            "--cutoff",
            "2026-07-31T23:00:00Z",
            "--limit",
            "1",
        ]
    )
    captured = capsys.readouterr()
    data = json.loads(captured.out)
    assert result == 0 and data["has_more"] and data["next_offset"] == 1
    event = data["items"][0]
    assert event["evidence"]["dataset"] == "MoRoOp"
    assert event["operation_id"]["status"] == "observed"


def test_cli_unknown_investigation_or_sql_not_exposed():
    import pytest

    from relay.cli import parser

    with pytest.raises(SystemExit):
        parser().parse_args(["query", "--sql", "SELECT * FROM qa"])
