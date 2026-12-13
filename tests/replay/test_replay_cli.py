"""CLI and session-resource checks against actual data; malformed commands are software tests."""

import json
from dataclasses import replace
from unittest.mock import patch

import pytest

from relay.cli import main
from relay.errors import RelayError
from relay.replay import ReplaySession

SHIFT = "2026_07_27_morning"


def test_scripted_and_interactive_commands(engine_store, tmp_path, capsys, monkeypatch):
    commands = [
        {"action": "forward", "count": 3},
        {"action": "play", "speed": 2},
        {"action": "advance", "elapsed_seconds": 0.5},
        {"action": "pause"},
        {"action": "speed", "speed": 0.5},
        {"action": "backward"},
        {"action": "reset"},
        {"action": "frame"},
    ]
    path = tmp_path / "commands.json"
    path.write_text(json.dumps(commands))
    args = ["replay", "--store", str(engine_store), "--shift", SHIFT, "--variant", "raw"]
    assert main(args + ["--commands", str(path)]) == 0
    trace = json.loads(capsys.readouterr().out)["trace"]
    assert len(trace) == len(commands)
    assert trace[-1]["frame"]["operations"] == []
    assert trace[2]["playback"]["playing"]
    assert not trace[3]["playback"]["playing"]
    import io

    monkeypatch.setattr("sys.stdin", io.StringIO("forward 2\nplay 2\nadvance 0.5\npause\nquit\n"))
    assert main(args + ["--interactive"]) == 0
    lines = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(lines) == 5 and lines[-1]["session_closed"]


@pytest.mark.parametrize(
    "payload",
    [
        None,
        {},
        [{"action": "seek"}],
        [{"action": "speed", "speed": "fast"}],
        [{"action": "unknown"}],
        [{"action": "forward", "count": -1}],
    ],
)
def test_invalid_software_commands_are_structured(engine_store, tmp_path, capsys, payload):
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(payload))
    assert (
        main(
            [
                "replay",
                "--store",
                str(engine_store),
                "--shift",
                SHIFT,
                "--variant",
                "raw",
                "--commands",
                str(path),
            ]
        )
        == 2
    )
    output = capsys.readouterr()
    assert not output.out
    assert json.loads(output.err)["event"] == "command_failed"


def test_session_verifies_and_connects_once_not_per_frame(engine_store):
    from relay import query

    with (
        patch.object(query, "verify_generation", wraps=query.verify_generation) as verify,
        patch.object(query, "connect", wraps=query.connect) as connect,
    ):
        with ReplaySession(engine_store, SHIFT, "raw") as session:
            for _ in range(30):
                session.step_forward()
                session.frame()
                session.evidence
            assert verify.call_count == 1 and connect.call_count == 1
            checkpoint = session._checkpoints[0]
            changed = replace(
                checkpoint, context=replace(session.context, reducer_version="software-test")
            )
            with pytest.raises(RelayError, match="Checkpoint belongs"):
                session._restore(changed)


def test_replay_timezone_equivalence_and_naive_rejection(engine_store):
    with ReplaySession(engine_store, SHIFT, "raw") as replay:
        expected = replay.seek("2026-07-27T07:00:00Z")
        assert replay.seek("2026-07-27T15:00:00+08:00") == expected
        with pytest.raises(RelayError):
            replay.seek("2026-07-27T07:00:00")
