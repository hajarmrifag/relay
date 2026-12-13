# ADR 002: immutable generations and atomic publication

Status: implemented.

Ingestion reuses the Phase 01 archive lock, individual hashes, schemas and counts. It requires both the archive and its exact Parquet inventory; QA bytes are verified but never loaded as analytical labels. Verification rejects missing/unexpected files, unreadable Parquet, schema/count drift and hash mismatches. A private generation copies and re-verifies the bytes before use, avoiding a verification/use race on mutable input paths.

A kernel file lock permits one writer per store. Readers pin a published generation and open read-only databases. The writer creates observations and snapshots databases, applies the checksummed schema initialization inside transactions, materializes typed projections, validates references/counts/dependency order and cycles, commits both, closes connections, computes artifact hashes and fsyncs the generation. A single `os.replace` of `current.json` publishes the complete pair. It is not claimed that two independent DuckDB transactions alone provide a cross-database atomic commit: the unpublished generation and pointer provide that boundary.

Controlled exceptions remove unpublished staging. SIGKILL can leave staging bytes, but cannot expose them through the current pointer. The next writer removes orphan staging while holding the lock; the kernel releases a crashed writer's lock. Published generations are retained for existing readers. Interrupted publication can leave an unreferenced complete generation, which is safe and intentionally not automatically deleted.

Generation fingerprints cover the reviewed source contract, schema SQL, ingestion/storage code and relevant software/transform versions. Idempotent ingestion still verifies original inputs and published artifact hashes; it does not merely trust that a database file exists. Explicit `--rebuild` creates another immutable generation. A changed schema/transform creates a new generation; there are no in-place migrations of published data.

This implementation targets local POSIX filesystems on macOS/Linux. The pointer and generation must share a filesystem. It does not claim distributed-writer coordination or remote/object-store atomicity. Atomic rename plus fsync is the local durability contract; physical power-loss behaviour is not experimentally proven. There is no automatic garbage collection of old published generations.
