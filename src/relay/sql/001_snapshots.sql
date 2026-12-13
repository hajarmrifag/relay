-- Schema version 1. Immutable generations are rebuilt; published databases are never migrated in place.
CREATE SCHEMA source;
CREATE SCHEMA analytical;
CREATE SCHEMA provenance;
CREATE TABLE provenance.metadata (key VARCHAR PRIMARY KEY, value VARCHAR NOT NULL);
CREATE TABLE provenance.schema_migrations (version INTEGER PRIMARY KEY, sql_sha256 VARCHAR NOT NULL);
CREATE TABLE provenance.files (
    path VARCHAR PRIMARY KEY, sha256 VARCHAR NOT NULL, bytes BIGINT NOT NULL,
    table_name VARCHAR NOT NULL, shift VARCHAR, row_count BIGINT NOT NULL, source_url VARCHAR NOT NULL,
    disposition VARCHAR NOT NULL
);

CREATE TABLE source.jobs (
    "id" VARCHAR PRIMARY KEY,
    "created_at" TIMESTAMPTZ,
    "payload" JSON,
    "operations" JSON,
    "state" VARCHAR,
    "outcome" VARCHAR,
    "termination_reason" VARCHAR,
    "release_date" TIMESTAMPTZ,
    "start_time" TIMESTAMPTZ,
    "due_date" TIMESTAMPTZ,
    "finish_time" TIMESTAMPTZ,
    dataset_id VARCHAR NOT NULL,
    dataset_version VARCHAR NOT NULL,
    shift VARCHAR,
    source_file VARCHAR NOT NULL,
    source_sha256 VARCHAR NOT NULL,
    source_row BIGINT NOT NULL,
    transform_version VARCHAR NOT NULL
);

CREATE TABLE source.operations (
    "id" VARCHAR PRIMARY KEY,
    "created_at" TIMESTAMPTZ,
    "payload" JSON,
    "priority" BIGINT,
    "job_id" VARCHAR,
    "dependencies" JSON,
    "state" VARCHAR,
    "outcome" VARCHAR,
    "termination_reason" VARCHAR,
    "retry_count" BIGINT,
    "start_time" TIMESTAMPTZ,
    "finish_time" TIMESTAMPTZ,
    dataset_id VARCHAR NOT NULL,
    dataset_version VARCHAR NOT NULL,
    shift VARCHAR,
    source_file VARCHAR NOT NULL,
    source_sha256 VARCHAR NOT NULL,
    source_row BIGINT NOT NULL,
    transform_version VARCHAR NOT NULL
);

CREATE TABLE source.kits (
    "kit_id" VARCHAR,
    "color" VARCHAR,
    "size" VARCHAR,
    "quantity" BIGINT,
    dataset_id VARCHAR NOT NULL,
    dataset_version VARCHAR NOT NULL,
    shift VARCHAR,
    source_file VARCHAR NOT NULL,
    source_sha256 VARCHAR NOT NULL,
    source_row BIGINT NOT NULL,
    transform_version VARCHAR NOT NULL
);

CREATE VIEW analytical.jobs AS
SELECT *, payload->>'job_type' AS job_type, payload->>'kit_id' AS kit_id
FROM source.jobs;
CREATE VIEW analytical.operations AS
SELECT *, payload->>'goal' AS goal, (payload->>'goal_soc')::BIGINT AS goal_soc
FROM source.operations;
CREATE VIEW analytical.dependencies AS
SELECT o.id AS operation_id, d.value->>'id' AS id,
       d.value->>'depends_on_operation_id' AS predecessor_id,
       d.value->>'dependency_type' AS dependency_type,
       (d.value->>'created_at')::TIMESTAMPTZ AS declared_created_at,
       d.key::BIGINT AS dependency_index,
       o.dataset_id, o.dataset_version, o.shift, o.source_file, o.source_sha256,
       o.source_row, o.transform_version
FROM source.operations o, json_each(o.dependencies) d;
CREATE VIEW analytical.job_membership AS
SELECT j.id AS job_id, m.value::VARCHAR AS quoted_operation_id,
       json_extract_string(m.value, '$') AS operation_id, m.key::BIGINT AS operation_index,
       j.shift FROM source.jobs j, json_each(j.operations) m;
