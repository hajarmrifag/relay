# ADR 001: approved source and phase boundaries

Status: accepted by the owner's Phase 01 review, 11 December 2026. [Approval recorded in gate #5](https://github.com/hajarmrifag/relay/issues/5).

Use the verified KTH MoRoOp 1.1.0 archive and reuse Phase 01 lock, file manifest, schema inventory and audit counts. Preserve the existing analysis scripts, reports and figures. DuckDB/Parquet is the analytical foundation. CODECO is deferred. No fleet fabrication, invented retries, predictive failure model, frontend, chatbot or live controller is authorized.

Publish an immutable generation containing separate observations and retrospective DuckDB databases plus the verified Parquet bytes. The historical query API opens only observations. Retrospective investigations explicitly open the snapshots database and may join observations. QA values are never loaded into either database. This is interface/data separation, not an access-control sandbox against the owner of local files.

Do not persist a continuous physical state inferred from sparse telemetry. Return last reported lifecycle values, an unknown terminal outcome when no eligible terminal event exists, and explicit missing/unavailable/not-applicable statuses. Event observation time governs query availability; embedded controller timestamps remain evidence values. Dependencies and snapshot job associations are retrospective and have no proven historical observation stream.
