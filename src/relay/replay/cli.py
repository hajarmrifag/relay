"""CLI adapter for reusable replay APIs; no server or graphical frontend."""

import argparse
import json
import shlex
import sys
from pathlib import Path
from typing import Any

from ..errors import RelayError
from ..serialization import json_default
from .commands import run_commands
from .session import ReplaySession

NAMES = frozenset(
    ["replay", "replay-evaluate", "replay-reconcile", "replay-examples", "replay-benchmark"]
)


def add_parsers(sub: Any) -> None:
    for name in sorted(NAMES):
        p = sub.add_parser(name)
        p.add_argument("--store", type=Path, default=Path(".local/engine"))
        p.add_argument("--output", type=Path)
        if name in ("replay", "replay-reconcile"):
            p.add_argument("--shift", required=True)
            p.add_argument("--variant", choices=["raw", "cleaned"], required=True)
            p.add_argument("--checkpoint-interval", type=int, default=128)
        if name == "replay":
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--commands", type=Path)
            g.add_argument("--seek")
            g.add_argument("--interactive", action="store_true")
            p.add_argument("--operation")
            p.add_argument("--access-cutoff")
        if name == "replay-reconcile":
            p.add_argument("--at", required=True)
        if name == "replay-examples":
            p.add_argument("--directory", type=Path, default=Path("reports/phase03/examples"))
            p.add_argument("--figures", type=Path, default=Path("figures/phase03"))
        if name == "replay-benchmark":
            p.add_argument("--runs", type=int, default=3)
            p.add_argument("--seek-samples", type=int, default=120)


def interactive(session: ReplaySession, operation_id: str | None) -> dict[str, Any]:
    if sys.stdin.isatty():
        sys.stderr.write(
            json.dumps(
                {
                    "event": "replay_help",
                    "commands": "seek ISO; forward N; backward N; reset; play SPEED; pause; advance SECONDS; speed N; frame; quit",
                }
            )
            + "\n"
        )
    for line in sys.stdin:
        words = shlex.split(line)
        if not words:
            continue
        if words[0] == "quit":
            break
        command: dict[str, Any] = {"action": words[0]}
        if words[0] == "seek":
            command["at"] = words[1]
        elif words[0] in ("forward", "backward"):
            command["count"] = int(words[1]) if len(words) > 1 else 1
        elif words[0] in ("play", "speed") and len(words) > 1:
            command["speed"] = float(words[1])
        elif words[0] == "advance":
            command["elapsed_seconds"] = float(words[1])
        print(
            json.dumps(
                run_commands(session, [command], operation_id)["trace"][0],
                default=json_default,
                sort_keys=True,
            )
        )
    return {"session_closed": True, "semantics": "interactive_history_only"}


def dispatch(args: argparse.Namespace) -> Any:
    if args.command == "replay":
        with ReplaySession(
            args.store,
            args.shift,
            args.variant,
            access_cutoff=args.access_cutoff,
            checkpoint_interval=args.checkpoint_interval,
        ) as session:
            if args.interactive:
                if args.output:
                    raise RelayError(
                        "INVALID_REPLAY_OUTPUT",
                        "Interactive replay writes JSONL to stdout.",
                        "Redirect stdout or use --commands with --output for a trace file.",
                    )
                return interactive(session, args.operation)
            try:
                commands = (
                    json.loads(args.commands.read_text())
                    if args.commands
                    else [{"action": "seek", "at": args.seek}]
                )
            except (OSError, ValueError) as exc:
                raise RelayError(
                    "INVALID_REPLAY_COMMANDS",
                    "Cannot read the replay command file.",
                    "Supply an existing UTF-8 file containing a JSON array of command objects.",
                ) from exc
            if not isinstance(commands, list) or not all(isinstance(c, dict) for c in commands):
                raise RelayError(
                    "INVALID_REPLAY_COMMANDS",
                    "Expected a JSON array of command objects.",
                    "Use action and its required timestamp/count/speed parameters.",
                )
            return run_commands(session, commands, args.operation)
    if args.command == "replay-reconcile":
        from .reconciliation import reconcile

        with ReplaySession(
            args.store, args.shift, args.variant, checkpoint_interval=args.checkpoint_interval
        ) as session:
            session.seek(args.at)
            return reconcile(session)
    if args.command == "replay-evaluate":
        from .evaluation import evaluate

        return evaluate(args.store)
    if args.command == "replay-examples":
        from .examples import examples

        return examples(args.store, args.directory, args.figures)
    if args.command == "replay-benchmark":
        from .benchmark import benchmark_replay

        return benchmark_replay(args.store, runs=args.runs, seek_samples=args.seek_samples)
    raise RelayError("UNKNOWN_REPLAY_COMMAND", "Unsupported replay command.", "Run relay --help.")
