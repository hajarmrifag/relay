"""Generate figures only from the pinned archive and deterministic audit outputs."""

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 10,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "figure.facecolor": "#fafaf7",
        "axes.facecolor": "#fafaf7",
        "axes.labelcolor": "#24323a",
        "text.color": "#24323a",
        "svg.hashsalt": "RELAY-Phase01",
    }
)
TEAL = "#137e81"
ORANGE = "#cb592d"
INK = "#24323a"
FOOTER = "Source: MoRoOp 1.1.0 · Klein et al., KTH · CC BY 4.0 · RELAY deterministic analysis"


def save(fig, name, out):
    fig.text(0.02, 0.015, FOOTER, fontsize=7, color="#56636a")
    fig.tight_layout(rect=[0, 0.05, 1, 0.98])
    fig.savefig(out / (name + ".png"), dpi=180)
    fig.savefig(out / (name + ".svg"), metadata={"Date": None})
    plt.close(fig)


def run(root, reports, out):
    out.mkdir(parents=True, exist_ok=True)
    inv = pd.read_csv(reports / "inventory.csv")
    counts = inv[inv.table.isin(["jobs", "operations", "dispatch_events"])].pivot(
        index="shift", columns="table", values="rows"
    )
    windows = pd.read_csv(reports / "shift_windows.csv").sort_values("first_robot_record")
    counts = counts.reindex(windows["shift"])
    labels = [
        s.replace("2026_", "")
        .replace("_morning", " AM")
        .replace("_evening", " PM")
        .replace("_", "/")
        for s in counts.index
    ]
    fig, axs = plt.subplots(1, 3, figsize=(13, 4))
    for ax, name, color in zip(axs, ["jobs", "operations", "dispatch_events"], [TEAL, INK, ORANGE]):
        ax.barh(labels, counts[name], color=color)
        ax.set_title(name.replace("_", " ").title())
        ax.set_xlabel("Recorded rows")
        for i, v in enumerate(counts[name]):
            ax.text(v, i, f" {v:,}", va="center", fontsize=8)
        ax.set_xlim(0, counts[name].max() * 1.2)
        ax.invert_yaxis()
    fig.suptitle("Nine released shifts · one physical laboratory AMR", fontsize=15)
    save(fig, "01_record_counts", out)
    fig, ax = plt.subplots(figsize=(9, 4.8))
    for name, color in [("robot_state_raw", INK), ("robot_state_cleaned", TEAL)]:
        gaps = pd.concat(
            [
                pd.read_parquet(p, columns=["created_at"])
                .created_at.diff()
                .dt.total_seconds()
                .dropna()
                for p in sorted(root.glob("*/*_" + name + ".parquet"))
            ],
            ignore_index=True,
        ).sort_values()
        ax.plot(
            gaps,
            np.arange(1, len(gaps) + 1) / len(gaps),
            label=f"{name} · {len(gaps):,} within-shift intervals",
            color=color,
        )
    ax.axvline(1, color=ORANGE, ls="--", lw=1, label="1 second")
    ax.set_xscale("log")
    ax.set_xlabel("Recorded interval (seconds, logarithmic scale)")
    ax.set_ylabel("Cumulative fraction of intervals")
    ax.set_title("Change-triggered storage produces irregular sampling")
    ax.legend(fontsize=8)
    save(fig, "02_sampling_intervals", out)
    late = pd.read_csv(reports / "job_lateness.csv")
    fig, ax = plt.subplots(figsize=(10, 4.5))
    data = [late[late["shift"] == s].lateness_seconds for s in counts.index]
    ax.boxplot(
        data,
        orientation="horizontal",
        tick_labels=labels,
        showfliers=True,
        flierprops={
            "markersize": 3,
            "markerfacecolor": ORANGE,
            "markeredgecolor": ORANGE,
        },
        medianprops={"color": TEAL, "linewidth": 2},
    )
    ax.axvline(0, color=ORANGE, ls="--")
    ax.set_xlabel("Finish time − generated due date (seconds)")
    ax.set_title("Successful jobs with due dates · negative values finish early")
    ax.invert_yaxis()
    save(fig, "03_job_lateness", out)
    shift = "2026_07_31_morning"
    r = pd.read_parquet(next((root / shift).glob("*_robot_state_cleaned.parquet")))
    o = pd.read_parquet(next((root / shift).glob("*_operations.parquet")))
    operation = o[o.id == "a0d6009d-6aea-4d3d-9f73-641f28711fdc"].iloc[0]
    start = operation.start_time - pd.Timedelta(seconds=30)
    end = operation.finish_time + pd.Timedelta(seconds=30)
    r = r[r.created_at.between(start, end)]
    fig, axs = plt.subplots(2, 1, figsize=(11, 5.5), sharex=True)
    speed = np.hypot(r.velocity_x, r.velocity_y)
    axs[0].scatter(r.created_at, speed, s=13, color=TEAL)
    axs[0].set_ylabel("Reported speed¹")
    axs[0].set_title(
        "Recorded goal obstruction during an operation that timed out · 31 July 2026 UTC"
    )
    stuck = r.stuck_reason != "None"
    axs[1].scatter(
        r.loc[stuck, "created_at"],
        [1] * int(stuck.sum()),
        marker="|",
        s=200,
        color=ORANGE,
        label="GoalObstructed observation",
    )
    axs[1].scatter(
        r.loc[~stuck, "created_at"],
        [0] * int((~stuck).sum()),
        marker="|",
        s=80,
        color=INK,
        label="None observation",
    )
    axs[1].set_yticks([0, 1], ["None", "GoalObstructed"])
    axs[1].set_ylim(-0.5, 1.5)
    axs[1].legend(fontsize=8, loc="upper left")
    for ax in axs:
        ax.axvline(operation.start_time, color=INK, ls=":", label="start")
        ax.axvline(operation.finish_time, color=ORANGE, ls="--", label="timeout")
    axs[0].legend(fontsize=8, loc="upper left")
    axs[1].set_xlim(start, end)
    axs[1].xaxis.set_major_formatter(
        mdates.DateFormatter("%H:%M:%S", tz=operation.start_time.tzinfo)
    )
    axs[1].set_xlabel("UTC · points show observations; gaps do not establish continuous blockage")
    fig.text(
        0.02,
        0.06,
        "¹ sqrt(velocity_x² + velocity_y²), in source velocity units; unit not asserted by Parquet schema.",
        fontsize=8,
    )
    save(fig, "04_recorded_timeout", out)
    diag = pd.read_csv(reports / "diagnostics_non_ok.csv")
    d = (
        diag[
            (diag.table == "cleaned")
            & (
                ~diag.name.isin(
                    [
                        "/Devices",
                        "/Localization",
                        "/Navigation",
                        "/Network",
                        "/System",
                        "/Wheels",
                    ]
                )
            )
        ]
        .groupby(["name", "level"])
        .observation_count.sum()
        .nlargest(12)
        .sort_values()
    )
    fig, ax = plt.subplots(figsize=(11, 5))
    ax.barh([f"{n} · {level}" for n, level in d.index], d.values, color=TEAL)
    ax.set_xscale("log")
    ax.set_xlabel(
        "Observation/status occurrences (log scale; repeated reports, not incident counts)"
    )
    ax.set_title("Most frequent non-Ok diagnostic names · cleaned observations")
    save(fig, "05_diagnostic_reports", out)
    print("Generated 5 figures in PNG and SVG")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=Path(".local/datasets/moroop-1.1.0/data"))
    p.add_argument("--reports", type=Path, default=Path("reports"))
    p.add_argument("--output", type=Path, default=Path("figures"))
    a = p.parse_args()
    run(a.data, a.reports, a.output)
