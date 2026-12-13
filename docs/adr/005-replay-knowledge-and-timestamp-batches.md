# ADR 005: replay historical knowledge, not continuous physical truth

Status: implemented for Phase 03 review.

A replay session pins one verified immutable observations generation, one released shift and an explicit raw/cleaned variant. It retains a read-only connection and source-order buffers; generation integrity is checked once per session, not per frame. Original observation times and embedded controller timestamps stay distinct. No snapshots or QA values are loaded by the replay module; retrospective reconciliation lives in a separate module/interface.

The virtual cursor is mutable only through validated controls. Its optional access ceiling is immutable and inclusive. Play/advance uses an explicitly supplied elapsed duration rather than a background wall-clock thread, making playback testable. Speed changes virtual time only. Seek/reset pause playback. End-of-recording clamps advance and pauses; no control silently crosses the chosen shift. The recording includes any original shift-file overrun, not an invented nominal eight-hour boundary.

Forward/backward steps move between distinct recorded timestamps. All records tied at a timestamp are admitted together, preserving inclusive historical access. The unified timeline still exposes individual records in deterministic observation-time, dispatch-before-robot, source-file/row order. This cross-source ordering is a serialization policy, not proven causal order or calibrated clock synchronization.

Reduction accepts explicit reported lifecycle changes and terminal-event outcomes, counts observed denied-start events, and records dispatcher control messages. It does not synthesize QUEUED, completion, physical retry or continuous current state from snapshots/absence. Unknown events, missing operation references, non-terminal outcome changes and contradictory old-value transitions are explicit notices. Current physical state remains unknown. Last robot values retain observation time, age, exact evidence and the warning that they are not continuously verified.

Cleaned telemetry is an upstream retrospectively curated subset, not a guaranteed live operator information set. Raw data is an archived/postprocessed recording too. Every frame carries this variant policy. [Measured 128-event session-local checkpoints](006-measured-session-buffers-and-checkpoints.md) retain immutable reported states and are keyed by generation/fingerprint/shift/variant/reducer context; restore refuses another context. No persisted checkpoint cache is introduced.
