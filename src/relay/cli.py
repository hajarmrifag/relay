"""Documented command-line entry point; JSON results on stdout, structured logs on stderr."""

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Sequence

from .contracts import Contract
from .errors import RelayError
from .ingest import ingest
from .models import EvidenceRef, utc_cutoff
from .query import HistoricalEngine, SnapshotEngine
from .serialization import json_default


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="relay", description="Verified offline robotics operations evidence engine"
    )
    sub = p.add_subparsers(dest="command", required=True)
    for name in [
        "ingest",
        "history",
        "events",
        "robots",
        "diagnostics",
        "snapshot",
        "dependencies",
        "evidence",
        "investigations",
        "benchmark",
    ]:
        s = sub.add_parser(name)
        s.add_argument("--store", type=Path, default=Path(".local/engine"))
        if name in ["ingest", "benchmark"]:
            s.add_argument("--source", type=Path, default=Path(".local/datasets/moroop-1.1.0"))
            s.add_argument("--project", type=Path, default=Path("."))
        if name == "ingest":
            s.add_argument("--rebuild", action="store_true")
        if name in ["history", "events", "robots", "diagnostics", "investigations"]:
            s.add_argument("--cutoff", required=True)
        if name in ["history", "events", "robots", "diagnostics", "snapshot", "dependencies"]:
            s.add_argument("--shift", required=True)
        if name in ["history", "dependencies"]:
            s.add_argument("--operation", required=True)
        if name in ["robots", "diagnostics", "investigations"]:
            s.add_argument("--variant", choices=["raw", "cleaned"], required=True)
        if name in ["robots", "diagnostics", "events"]:
            s.add_argument("--limit", type=int, default=1000)
            s.add_argument("--offset", type=int, default=0)
        if name == "events":
            s.add_argument("--operation")
            s.add_argument("--event-type")
        if name == "robots":
            s.add_argument("--since")
        if name == "diagnostics":
            s.add_argument("--name")
            s.add_argument("--level")
        if name == "snapshot":
            s.add_argument("--entity", choices=["job", "operation"], required=True)
            s.add_argument("--id", required=True)
        if name == "dependencies":
            s.add_argument(
                "--direction", choices=["ancestors", "descendants", "direct"], default="ancestors"
            )
        if name == "evidence":
            s.add_argument("--reference", type=Path, required=True)
            s.add_argument("--mode", choices=["historical", "retrospective"], required=True)
            s.add_argument("--cutoff")
        if name in ["investigations", "benchmark"]:
            s.add_argument("--output", type=Path)
        if name == "benchmark":
            s.add_argument("--runs", type=int, default=3)
            s.add_argument("--warm-runs", type=int, default=5)
    from .replay.cli import add_parsers

    add_parsers(sub)
    return p


def dispatch(a: argparse.Namespace) -> Any:
    from .replay.cli import NAMES
    from .replay.cli import dispatch as replay_dispatch

    if a.command in NAMES:
        return replay_dispatch(a)
    if a.command == "ingest":
        return ingest(a.source, a.store, Contract.load(a.project), rebuild=a.rebuild)
    if a.command in ["history", "events", "robots", "diagnostics"]:
        with HistoricalEngine(a.store, a.cutoff) as engine:
            if a.command == "history":
                return engine.operation_history(a.shift, a.operation)
            if a.command == "events":
                return engine.events(
                    a.shift,
                    operation_id=a.operation,
                    event_type=a.event_type,
                    limit=a.limit,
                    offset=a.offset,
                )
            if a.command == "robots":
                return engine.robots(
                    a.shift, a.variant, since=a.since, limit=a.limit, offset=a.offset
                )
            return engine.diagnostics(
                a.shift, a.variant, name=a.name, level=a.level, limit=a.limit, offset=a.offset
            )
    if a.command == "evidence":
        try:
            ref = EvidenceRef(**json.loads(a.reference.read_text()))
        except (TypeError, ValueError, OSError) as exc:
            raise RelayError(
                "INVALID_REFERENCE",
                "Cannot parse the evidence reference.",
                "Supply a JSON object with the exact EvidenceRef fields returned by a query.",
            ) from exc
        if a.mode == "historical":
            if a.cutoff is None:
                raise RelayError(
                    "CUTOFF_REQUIRED",
                    "Historical evidence requires an explicit cutoff.",
                    "Pass --cutoff with a timezone-aware ISO timestamp.",
                )
            with HistoricalEngine(a.store, a.cutoff) as engine:
                return engine.evidence.resolve(ref)
        with SnapshotEngine(a.store) as snapshots:
            return snapshots.evidence.resolve(ref)
    if a.command in ["snapshot", "dependencies", "investigations"]:
        with SnapshotEngine(a.store) as snapshots:
            if a.command == "snapshot":
                return (
                    snapshots.job(a.shift, a.id)
                    if a.entity == "job"
                    else snapshots.operation(a.shift, a.id)
                )
            if a.command == "dependencies":
                return snapshots.dependencies(a.shift, a.operation, direction=a.direction)
            return {
                "scope": "explicit_retrospective_investigation",
                "cutoff": utc_cutoff(a.cutoff),
                "variant": a.variant,
                "results": [
                    snapshots.investigate(
                        name,
                        a.cutoff,
                        variant=a.variant if name == "diagnostic_conditions" else None,
                    )
                    for name in [
                        "timeouts",
                        "denied_starts",
                        "diagnostic_conditions",
                        "missing_terminals",
                    ]
                ],
            }
    if a.command == "benchmark":
        from .benchmark import benchmark

        return benchmark(
            a.source, a.store, Contract.load(a.project), runs=a.runs, warm_runs=a.warm_runs
        )
    raise RelayError("INVALID_COMMAND", "Unknown command.", "Run relay --help.")


def main(argv: Sequence[str] | None = None) -> int:
    args = parser().parse_args(argv)
    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(logging.Formatter("%(message)s"))
    log = logging.getLogger("relay")
    previous_handlers, previous_level = log.handlers[:], log.level
    log.handlers = [handler]
    log.setLevel(logging.INFO)
    try:
        result = dispatch(args)
        encoded = (
            json.dumps(
                result,
                default=json_default,
                indent=None if getattr(args, "interactive", False) else 2,
                sort_keys=True,
                allow_nan=False,
            )
            + "\n"
        )
        output = getattr(args, "output", None)
        if output:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(encoded)
        else:
            sys.stdout.write(encoded)
        return 0
    except RelayError as exc:
        sys.stderr.write(
            json.dumps({"event": "command_failed", "error": exc.as_dict()}, default=json_default)
            + "\n"
        )
        return 2
    except KeyboardInterrupt:
        sys.stderr.write(
            json.dumps(
                {
                    "event": "command_interrupted",
                    "hint": "Retry ingestion; unpublished staging is recovered automatically.",
                }
            )
            + "\n"
        )
        return 130
    except Exception as exc:
        error = RelayError(
            "COMMAND_FAILED",
            "Command could not complete.",
            "Check paths, permissions, free disk space and installed versions; preserve stderr for diagnosis.",
            error_type=type(exc).__name__,
            detail=str(exc),
        )
        sys.stderr.write(json.dumps({"event": "command_failed", "error": error.as_dict()}) + "\n")
        return 2
    finally:
        log.handlers = previous_handlers
        log.setLevel(previous_level)
        handler.close()


if __name__ == "__main__":
    raise SystemExit(main())
