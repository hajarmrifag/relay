# ADR 004: source-backed materialization and honest software measurements

Status: implemented.

Keep exact reviewed Parquet bytes in each immutable generation, and materialize typed DuckDB records/projections for repeat investigations. Expanded diagnostic tables are materialized separately for raw and cleaned observations. This costs local disk space but permits stable read-only readers and evidence lookup without depending on mutable source paths. No Kafka, remote service, annotation store or live-robot integration is introduced.

The original Parquet schema inventory remains the contract. DuckDB initialization uses explicit types and source fields; it does not union incompatible schemas. Original source identifiers, hash and row ordinal survive normalization. Robot goal timestamps use exact integer nanoseconds because timezone-aware SQL timestamps have coarser precision; source evidence remains authoritative. Refer to [DuckDB timestamp types](https://duckdb.org/docs/2.0/sql/data_types/timestamp) and [Parquet ingestion](https://duckdb.org/docs/2.0/data/parquet/overview).

Measure actual end-to-end new-generation ingestion, verified idempotent reuse, new-process reader/query execution and warm-connection queries. Include verification, source copying, database work and fsync in ingestion timing. Separate opening/hash cost, query/DTO cost and whole-process cost. Store every sample, repetition count, hardware, relevant software versions, source/database sizes, cutoff and transform fingerprint. Do not label process-cold measurements OS-cache-cold: verification necessarily reads files and OS caches are neither flushed nor controlled.

Performance data describes this small campaign on the measured host. It does not demonstrate robot reliability, incident-detection accuracy, scalability to fleets, or a service-level objective. CI exercises the benchmark but does not compare environment-specific timings to golden numbers. Source-linked SQL findings are deterministic and are compared across runs/platforms; elapsed timings are expected to vary.
