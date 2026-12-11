"""Analysis-only time policy. Final snapshot values are never creation-time features."""

import pandas as pd

CREATION_FIELDS = {
    "jobs": ("id", "created_at", "payload", "release_date", "due_date"),
    "operations": ("id", "created_at", "payload", "priority", "job_id"),
}
FINAL_FIELDS = frozenset(
    {
        "state",
        "outcome",
        "termination_reason",
        "retry_count",
        "start_time",
        "finish_time",
    }
)


def observations_as_of(frame, cutoff):
    cutoff = pd.Timestamp(cutoff)
    if cutoff.tzinfo is None:
        raise ValueError("Cutoff must be timezone aware")
    return frame.loc[frame.created_at <= cutoff].copy()


def creation_features(frame, table):
    """Project specified request fields; exclude final membership and dependency revisions."""
    return frame.loc[:, list(CREATION_FIELDS[table])].copy()
