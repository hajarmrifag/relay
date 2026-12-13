"""Testable command runner and focused historical traces for the CLI."""

from dataclasses import asdict
from typing import Any

from ..errors import RelayError
from .session import ReplaySession


def focused_frame(session: ReplaySession, operation_id: str | None = None) -> dict[str, Any]:
    frame = session.frame()
    result = asdict(frame)
    if operation_id is not None:
        op = session.operation(operation_id)
        result["operations"] = [asdict(op)] if op else []
        result["operation_filter"] = operation_id
    return result


def run_commands(
    session: ReplaySession, commands: list[dict[str, Any]], operation_id: str | None = None
) -> dict[str, Any]:
    trace = []
    for command in commands:
        action = command.get("action")
        if not isinstance(action, str):
            raise RelayError(
                "INVALID_REPLAY_COMMAND",
                "Command action must be a string.",
                "Supply an action such as seek, forward or frame.",
            )
        required = {"seek": "at", "advance": "elapsed_seconds", "speed": "speed"}
        if action in required and required[action] not in command:
            raise RelayError(
                "INVALID_REPLAY_COMMAND",
                "Replay command is missing a required parameter.",
                "Supply at for seek, elapsed_seconds for advance, or speed for speed.",
                action=action,
                parameter=required[action],
            )
        for key in ("speed", "elapsed_seconds"):
            value = command.get(key)
            if value is not None and (
                isinstance(value, bool) or not isinstance(value, (int, float))
            ):
                raise RelayError(
                    "INVALID_REPLAY_COMMAND",
                    "Playback parameters must be numbers.",
                    "Supply a JSON number for speed and elapsed_seconds.",
                    parameter=key,
                )
        if action == "seek":
            session.seek(command["at"])
        elif action == "forward":
            session.step_forward(command.get("count", 1))
        elif action == "backward":
            session.step_backward(command.get("count", 1))
        elif action == "reset":
            session.reset()
        elif action == "play":
            session.play(command.get("speed"))
        elif action == "pause":
            session.pause()
        elif action == "advance":
            session.advance(command["elapsed_seconds"])
        elif action == "speed":
            session.set_speed(command["speed"])
        elif action != "frame":
            raise RelayError(
                "UNKNOWN_REPLAY_COMMAND",
                "Unsupported replay command.",
                "Use seek/forward/backward/reset/play/pause/advance/speed/frame.",
                action=action,
            )
        trace.append(
            {
                "command": command,
                "playback": asdict(session.status),
                "frame": focused_frame(session, operation_id),
            }
        )
    return {
        "context": asdict(session.context),
        "recording_metadata": {
            "start": session.start,
            "end": session.end,
            "recorded_end": session.recorded_end,
            "semantics": "archive_bounds_not_historical_knowledge",
        },
        "trace": trace,
    }
