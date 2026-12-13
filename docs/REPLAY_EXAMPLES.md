# Recorded replay demonstrations

Generated from actual observations by `relay replay-examples`; metadata and source references are in [the index](../reports/phase03/examples/index.json). All times below are UTC observation times. These are recorded investigation examples, not independently adjudicated incident labels. Raw archived telemetry is selected explicitly.

Each machine-readable trace focuses one operation at first observation, reported start, one microsecond before the terminal event and its inclusive boundary; the incomplete case stops at the recording horizon. JSON observation sidecars contain every plotted sample, its computed speed, reported obstruction category and original Parquet evidence reference. Figures use actual sample points without interpolation. A terminal `COMPLETED` lifecycle and `FAILURE` outcome are separate source fields.

## normal success

Shift `2026_07_27_morning`; operation `82d877e5-2ffb-4204-a9f5-b6416d67d710`.

| Boundary | Observation cutoff | Reported lifecycle | Terminal outcome |
|---|---|---|---|
| first_observed | 2026-07-27T06:00:03.970000+00:00 | unknown | unknown |
| start_observed | 2026-07-27T06:00:09.580000+00:00 | RUNNING | unknown |
| one_microsecond_before_terminal | 2026-07-27T06:01:18.569999+00:00 | RUNNING | unknown |
| at_terminal_observation | 2026-07-27T06:01:18.570000+00:00 | COMPLETED | SUCCESS |

The plotted window contains 65 actual telemetry points; reported `stuck_reason` counts are `{"None": 65}`. These are observation counts, not continuous durations.

This is a recorded SUCCESS example; it is not a claim of independently verified physical task execution.

[Historical trace](../reports/phase03/examples/normal_success.json) · [Plotted observations and evidence](../reports/phase03/examples/normal_success_observations.json)

![normal_success timeline](../figures/phase03/normal_success.png)

## july27 timeout

Shift `2026_07_27_evening`; operation `26515ac5-cdb6-4001-aca2-5ecc89466bdf`.

| Boundary | Observation cutoff | Reported lifecycle | Terminal outcome |
|---|---|---|---|
| first_observed | 2026-07-27T19:03:15.200000+00:00 | unknown | unknown |
| start_observed | 2026-07-27T19:03:26.190000+00:00 | RUNNING | unknown |
| one_microsecond_before_terminal | 2026-07-27T19:08:26.299999+00:00 | RUNNING | unknown |
| at_terminal_observation | 2026-07-27T19:08:26.300000+00:00 | COMPLETED | FAILURE |

The plotted window contains 23 actual telemetry points; reported `stuck_reason` counts are `{"None": 23}`. These are observation counts, not continuous durations.

The failure outcome becomes available exactly at the observed terminal-event boundary. Timeout classification comes from the separate source-linked Phase 02 investigation; the replay does not classify an earlier frame as failed.

[Historical trace](../reports/phase03/examples/july27_timeout.json) · [Plotted observations and evidence](../reports/phase03/examples/july27_timeout_observations.json)

![july27_timeout timeline](../figures/phase03/july27_timeout.png)

## july31 obstruction timeout

Shift `2026_07_31_morning`; operation `a0d6009d-6aea-4d3d-9f73-641f28711fdc`.

| Boundary | Observation cutoff | Reported lifecycle | Terminal outcome |
|---|---|---|---|
| first_observed | 2026-07-31T12:15:28.960000+00:00 | unknown | unknown |
| start_observed | 2026-07-31T12:18:25.400000+00:00 | RUNNING | unknown |
| one_microsecond_before_terminal | 2026-07-31T12:23:25.519999+00:00 | RUNNING | unknown |
| at_terminal_observation | 2026-07-31T12:23:25.520000+00:00 | COMPLETED | FAILURE |

The plotted window contains 33 actual telemetry points; reported `stuck_reason` counts are `{"GoalObstructed": 5, "None": 28}`. These are observation counts, not continuous durations.

Obstruction reports and the timeout occur in the selected temporal window. Their overlap does not identify root cause, prove continuous obstruction or establish physical recovery.

[Historical trace](../reports/phase03/examples/july31_obstruction_timeout.json) · [Plotted observations and evidence](../reports/phase03/examples/july31_obstruction_timeout_observations.json)

![july31_obstruction_timeout timeline](../figures/phase03/july31_obstruction_timeout.png)

## charging unknown

Shift `2026_07_29_morning`; operation `5cb16259-896d-4bac-93b0-ea40080f5ef8`.

| Boundary | Observation cutoff | Reported lifecycle | Terminal outcome |
|---|---|---|---|
| first_observed | 2026-07-29T14:00:03.290000+00:00 | unknown | unknown |
| start_observed | 2026-07-29T14:01:38.790000+00:00 | RUNNING | unknown |
| recording_horizon | 2026-07-29T14:01:59.220000+00:00 | RUNNING | unknown |

The plotted window contains 80 actual telemetry points; reported `stuck_reason` counts are `{"None": 80}`. These are observation counts, not continuous durations.

The last reported lifecycle is RUNNING and no terminal outcome is observed. The separate retrospective comparison sees a SUCCESS snapshot, but playback never generates a completion event. This is unresolved recorded history, not evidence of a physical charging failure.

[Historical trace](../reports/phase03/examples/charging_unknown.json) · [Plotted observations and evidence](../reports/phase03/examples/charging_unknown_observations.json)

![charging_unknown timeline](../figures/phase03/charging_unknown.png)

Reproduce all figures/traces with `make replay-examples`. Compare every data value and source hash with `make verify-phase03`; only local generation identifiers/fingerprints and output paths are normalized. The [unit investigation](COORDINATE_SEMANTICS.md) supports the paper's linear-velocity convention but no warehouse geometry, interpolated trajectories or calibrated physical headings.
