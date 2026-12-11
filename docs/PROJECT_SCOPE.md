# RELAY scope and Phase 01 review gate

RELAY means Robotics Operations Intelligence and Incident Response. Its defensible portfolio focus is reconstructing and explaining recorded operations of a physical laboratory AMR through deterministic, traceable data analysis. Phase 01 establishes the evidence base; it does not implement an operational product.

## Delivered boundary

Source verification and version locks; an immutable download and file manifest; every Parquet schema and record count; missingness, duplicates, dependency and relational checks; actual incident evidence; exploratory figures; temporal leakage safeguards; validation tests; a documented architecture proposal and GitHub backlog. Every measured claim maps to a script and generated report. No frontend, chatbot, complete backend, live robot connection, predictive model, fabricated workload, or benchmark result is included.

## What incidents can be supported

| Category | Available evidence | Defensible detection and evaluation | Limit |
|---|---|---|---|
| Recorded operation timeout | `operation_failed`, outcome FAILURE, reason TIMEOUT | Exact event extraction and reconciliation with final operation/job records | Only eight recorded operations; no reliable predictive generalisation claim |
| Reported obstruction | `stuck_reason`, selected navigation diagnostics, time overlap with operation | Identify observed reason changes and corroborating records; measure observation spans | Sparse observations; no independent obstacle annotations, cause or continuous duration |
| Dispatcher pause/stop | Explicit dispatcher events | Extract timestamps and match control-state sequences | A pause/stop may be intentional; do not label it an outage without evidence |
| Late job completion | Finish time and generated due date for completed kit-supply jobs | Exact retrospective lateness; censor unfinished jobs at any analysis cutoff | Generated due dates, not customer service-level agreements; causes are unproven |
| Diagnostic degradation | Named Warning/Error/Stale reports, e.g. camera frequency, wheel feedback, clock | Locate and group reported statuses with explicit grouping policy | Repeated statuses are not independent incidents or certified hardware failures |
| Telemetry/data quality | Raw/cleaned membership, invalid state-of-charge values, missing terminal events | Deterministic validity rules and explicit known exceptions | Author cleaning algorithm is not fully specified; silence is not proof of lost telemetry |
| Recorded retry | `retry_count` | Can inspect and count; current dataset has no positive examples | Cannot evaluate retry detection, recovery success, or backoff policies |
| Charging behaviour | Wheel SoC and charging indicators; charging jobs | Descriptive state comparison and observed charging transitions | Battery health, capacity loss, energy use and confirmed charger faults unsupported |
| Network/clock anomaly report | MQTT disconnect and clock diagnostic messages | Show recorded reports with row IDs | No packet traces or clock-offset calibration; cannot infer sustained outage or root cause |
| Fleet congestion, collisions, safety failures, cyberattack, mechanical wear | No independent ground truth | Unsupported | Do not create labels or benchmark claims |

Counts and representative records are in [DATA_AUDIT.md](DATA_AUDIT.md). A detector that merely reads the same field used as its label demonstrates extraction, not independently measured diagnostic accuracy. There are no performance scores in Phase 01.

## Evaluation proposal for a later phase

Start with retrospective evidence retrieval and event reconstruction. Independently adjudicate a small set of cases with source record identifiers and confidence notes before evaluating any rule. Distinguish a reported condition from a verified physical fault. Pre-register the episode gap policy, minimum observation count, observation-time versus controller-time handling and treatment of missing evidence. Report censored or uncertain states explicitly.

For predictive experiments, split by whole shift and chronology, keep related jobs/operations and adjacent windows together, and fit thresholds or transformations only on training shifts. Do not randomly split correlated robot observations. With sparse failures, prioritise case-based evaluation and transparent denominators over a high accuracy number. Reserve QA gold answers, natural-language gold, flags, expected responses and trap answers for evaluation only. A hand-authored QA test set is not a train/test corpus for reliable learning curves.

## Unsupported assumptions and remaining decisions

A single robot is not a fleet; the physical layout and stochastic workload do not represent customer operations. No commercial Geek+ data is present. The excluded 30 July evening shift is not available for incident reconstruction; its generator bug is a paper-described exclusion, not a detected incident. The pipeline recorded changes rather than complete fixed-rate observations. Counts cannot be converted directly to time utilisation. Cleaned data is a curated subset of raw data, not a second independent experiment.

Cross-clock alignment is not calibrated, and some diagnostics report an unsynchronised clock. Final job/operation snapshots are not histories. Two successful operations lack terminal dispatch events; their live replay status must remain uncertain until supported by other permitted evidence. A data gap does not establish an outage, a low wheel charge does not establish battery failure, and observation overlap does not establish causation.

Human review should approve incident vocabulary, data quality exceptions, temporal access rules, the minimum replay architecture, evidence presentation and evaluation limits. The GitHub Phase 01 review-gate issue remains open. No Phase 02 implementation begins until that review.
