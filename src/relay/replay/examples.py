"""Recorded cases and timeline figures, using observations only for playback traces."""

import json
import math
from datetime import timedelta
from pathlib import Path
from typing import Any

from ..evidence import reference
from ..serialization import json_default
from .commands import run_commands
from .session import ReplaySession

CASES = (
    ("normal_success", "2026_07_27_morning", "82d877e5-2ffb-4204-a9f5-b6416d67d710"),
    ("july27_timeout", "2026_07_27_evening", "26515ac5-cdb6-4001-aca2-5ecc89466bdf"),
    ("july31_obstruction_timeout", "2026_07_31_morning", "a0d6009d-6aea-4d3d-9f73-641f28711fdc"),
    ("charging_unknown", "2026_07_29_morning", "5cb16259-896d-4bac-93b0-ea40080f5ef8"),
)


def examples(store: Path, output: Path, figures: Path) -> dict[str, Any]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.dates as mdates
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "svg.hashsalt": "RELAY-phase03",
            "font.family": "DejaVu Sans",
            "font.size": 9,
            "axes.spines.top": False,
            "axes.spines.right": False,
        }
    )
    output.mkdir(parents=True, exist_ok=True)
    figures.mkdir(parents=True, exist_ok=True)
    index = []
    for name, shift, ident in CASES:
        with ReplaySession(store, shift, "raw", checkpoint_interval=128) as s:
            events = [e for e in s._events if e.operation_id.value == ident]
            first = events[0].observed_at
            start = next(e.observed_at for e in events if e.event_type == "operation_started")
            terminal = next(
                (e for e in events if e.event_type in ("operation_completed", "operation_failed")),
                None,
            )
            points = [("first_observed", first), ("start_observed", start)]
            if terminal:
                points.extend(
                    [
                        (
                            "one_microsecond_before_terminal",
                            terminal.observed_at - timedelta(microseconds=1),
                        ),
                        ("at_terminal_observation", terminal.observed_at),
                    ]
                )
            else:
                points.append(("recording_horizon", s.end))
            trace = run_commands(
                s,
                [{"action": "seek", "at": at.isoformat(), "label": label} for label, at in points],
                ident,
            )
            trace["case"] = name
            trace["interpretation"] = (
                "recorded temporal overlap only; no root cause, continuous obstruction/outage duration, or physical outcome inferred"
            )
            # Resolve every evidence reference used by the focused operation state.
            for event in events:
                if event.observed_at <= s.cutoff:
                    s.evidence.resolve(event.evidence)
            path = output / (name + ".json")
            path.write_text(
                json.dumps(trace, default=json_default, indent=2, sort_keys=True) + "\n"
            )
            lower = max(s.start, first - timedelta(seconds=5))
            upper = min(
                s.end, (terminal.observed_at + timedelta(seconds=10)) if terminal else s.end
            )
            rows = [r for r in s._robot_rows if lower <= r["created_at"] <= upper]
            observations = {
                "case": name,
                "shift": shift,
                "variant": "raw",
                "window": {"since": lower, "until": upper, "inclusive": True},
                "semantics": "plotted_actual_samples; temporal_overlap_not_causation_or_continuous_duration",
                "samples": [
                    {
                        "observed_at": r["created_at"],
                        "reported_speed_m_s_paper_convention": math.hypot(
                            r["velocity_x"], r["velocity_y"]
                        ),
                        "stuck_reason": r["stuck_reason"],
                        "evidence": reference(r, "robot_state_raw", str(r["id"])),
                    }
                    for r in rows
                ],
            }
            (output / (name + "_observations.json")).write_text(
                json.dumps(observations, default=json_default, indent=2, sort_keys=True) + "\n"
            )
            fig, axes = plt.subplots(
                3, 1, figsize=(11, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1, 1]}
            )
            axes[0].scatter(
                [r["created_at"] for r in rows],
                [math.hypot(r["velocity_x"], r["velocity_y"]) for r in rows],
                s=10,
                color="#147f83",
            )
            axes[0].set_ylabel("Reported speed\n(m/s, paper convention)")
            reason = {"None": 0, "ObstacleInTheWay": 1, "GoalObstructed": 2}
            axes[1].scatter(
                [r["created_at"] for r in rows],
                [reason.get(r["stuck_reason"], 3) for r in rows],
                s=16,
                color="#c4562b",
            )
            axes[1].set_yticks([0, 1, 2, 3], ["None", "Obstacle", "Goal obstructed", "Other"])
            axes[1].set_ylim(-0.5, 3.5)
            for i, event in enumerate(events):
                axes[2].scatter([event.observed_at], [0], marker="|", s=160, color="#25343e")
                axes[2].annotate(
                    event.event_type.removeprefix("operation_"),
                    (event.observed_at, 0),
                    xytext=(0, 8 + (i % 2) * 14),
                    textcoords="offset points",
                    rotation=20,
                    fontsize=7,
                )
            axes[2].set_yticks([])
            axes[2].set_ylim(-0.5, 1)
            axes[2].set_ylabel("Dispatch\nevidence")
            if terminal:
                for ax in axes:
                    ax.axvline(terminal.observed_at, color="#b44429", ls="--", lw=1)
            axes[2].set_xlim(lower, upper)
            axes[2].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M:%S", tz=first.tzinfo))
            axes[2].set_xlabel(
                "UTC · points are actual observations; gaps are not continuously observed intervals"
            )
            fig.suptitle(
                name.replace("_", " ") + " · " + shift + "\nOperation " + ident, fontsize=11
            )
            fig.text(
                0.02,
                0.015,
                "Source: MoRoOp 1.1.0 · Klein et al., KTH · CC BY 4.0 · raw archived recording; no causal or floor-plan reconstruction",
                fontsize=7,
            )
            fig.tight_layout(rect=(0, 0.04, 1, 0.91))
            fig.savefig(figures / (name + ".png"), dpi=160)
            fig.savefig(figures / (name + ".svg"), metadata={"Date": None})
            plt.close(fig)
            final = s.operation(ident)
            index.append(
                {
                    "case": name,
                    "shift": shift,
                    "operation_id": ident,
                    "events": len(events),
                    "telemetry_points_in_figure": len(rows),
                    "terminal_outcome_status": final.outcome.status if final else "unavailable",
                    "terminal_outcome": final.outcome.value if final else None,
                    "trace_path": str(path),
                    "observation_path": str(output / (name + "_observations.json")),
                    "figure": str(figures / (name + ".png")),
                }
            )
    result = {
        "cases": index,
        "semantics": "recorded playback examples, not independently adjudicated incidents",
        "dataset": "MoRoOp",
        "version": "1.1.0",
    }
    (output / "index.json").write_text(
        json.dumps(result, default=json_default, indent=2, sort_keys=True) + "\n"
    )
    return result
