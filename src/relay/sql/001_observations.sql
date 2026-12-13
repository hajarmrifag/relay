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

CREATE TABLE source.dispatch_events (
    "id" VARCHAR PRIMARY KEY,
    "created_at" TIMESTAMPTZ,
    "event_type" VARCHAR,
    "operation_id" VARCHAR,
    "changes" JSON,
    "meta_data" JSON,
    dataset_id VARCHAR NOT NULL,
    dataset_version VARCHAR NOT NULL,
    shift VARCHAR,
    source_file VARCHAR NOT NULL,
    source_sha256 VARCHAR NOT NULL,
    source_row BIGINT NOT NULL,
    transform_version VARCHAR NOT NULL
);

CREATE TABLE source.robot_state_raw (
    "id" BIGINT PRIMARY KEY,
    "created_at" TIMESTAMPTZ,
    "operating_mode" VARCHAR,
    "state" VARCHAR,
    "stuck_reason" VARCHAR,
    "pos_x" DOUBLE,
    "pos_y" DOUBLE,
    "pos_theta" DOUBLE,
    "velocity_x" DOUBLE,
    "velocity_y" DOUBLE,
    "velocity_omega" DOUBLE,
    "current_position_id" BIGINT,
    "navigating_to_position_id" BIGINT,
    "last_navigated_position_id" BIGINT,
    next_goal_epoch_ns BIGINT,
    "tl_charge_state" BIGINT,
    "tr_charge_state" BIGINT,
    "bl_charge_state" BIGINT,
    "br_charge_state" BIGINT,
    "is_robot_charging" BOOLEAN,
    "tl_charging" BOOLEAN,
    "tr_charging" BOOLEAN,
    "bl_charging" BOOLEAN,
    "br_charging" BOOLEAN,
    "robot_uptime" DOUBLE,
    "diagnostics" JSON,
    dataset_id VARCHAR NOT NULL,
    dataset_version VARCHAR NOT NULL,
    shift VARCHAR,
    source_file VARCHAR NOT NULL,
    source_sha256 VARCHAR NOT NULL,
    source_row BIGINT NOT NULL,
    transform_version VARCHAR NOT NULL
);

CREATE TABLE source.robot_state_cleaned (
    "id" BIGINT PRIMARY KEY,
    "created_at" TIMESTAMPTZ,
    "operating_mode" VARCHAR,
    "state" VARCHAR,
    "stuck_reason" VARCHAR,
    "pos_x" DOUBLE,
    "pos_y" DOUBLE,
    "pos_theta" DOUBLE,
    "velocity_x" DOUBLE,
    "velocity_y" DOUBLE,
    "velocity_omega" DOUBLE,
    "current_position_id" BIGINT,
    "navigating_to_position_id" BIGINT,
    "last_navigated_position_id" BIGINT,
    next_goal_epoch_ns BIGINT,
    "tl_charge_state" BIGINT,
    "tr_charge_state" BIGINT,
    "bl_charge_state" BIGINT,
    "br_charge_state" BIGINT,
    "is_robot_charging" BOOLEAN,
    "tl_charging" BOOLEAN,
    "tr_charging" BOOLEAN,
    "bl_charging" BOOLEAN,
    "br_charging" BOOLEAN,
    "robot_uptime" DOUBLE,
    "diagnostics" JSON,
    dataset_id VARCHAR NOT NULL,
    dataset_version VARCHAR NOT NULL,
    shift VARCHAR,
    source_file VARCHAR NOT NULL,
    source_sha256 VARCHAR NOT NULL,
    source_row BIGINT NOT NULL,
    transform_version VARCHAR NOT NULL
);

CREATE VIEW analytical.events AS SELECT * FROM source.dispatch_events;
CREATE VIEW analytical.changes AS
SELECT e.id AS event_id, e.created_at AS observed_at, e.operation_id,
       c.key::BIGINT AS change_index, c.value->>'field' AS field,
       c.value->'old_value' AS old_value, c.value->'new_value' AS new_value,
       CASE WHEN c.value->>'field' IN ('start_time','finish_time')
            THEN try_cast(c.value->>'new_value' AS TIMESTAMPTZ) END AS embedded_lifecycle_at,
       e.dataset_id, e.dataset_version, e.shift, e.source_file, e.source_sha256,
       e.source_row, e.transform_version
FROM source.dispatch_events e, json_each(e.changes) c;
CREATE VIEW analytical.robot_raw AS SELECT * FROM source.robot_state_raw;
CREATE VIEW analytical.robot_cleaned AS SELECT * FROM source.robot_state_cleaned;

CREATE TABLE analytical.diagnostics_raw AS
SELECT r.id AS observation_id, r.created_at AS observed_at,
       d.key::BIGINT AS diagnostic_index, d.value->>'name' AS name,
       d.value->>'level' AS level, d.value->>'message' AS message,
       d.value->>'hardwareId' AS hardware_id, d.value->'values' AS values_json,
       r.dataset_id, r.dataset_version, r.shift, r.source_file, r.source_sha256,
       r.source_row, r.transform_version
FROM source.robot_state_raw r, json_each(r.diagnostics, '$.statuses') d;

CREATE TABLE analytical.diagnostics_cleaned AS
SELECT r.id AS observation_id, r.created_at AS observed_at,
       d.key::BIGINT AS diagnostic_index, d.value->>'name' AS name,
       d.value->>'level' AS level, d.value->>'message' AS message,
       d.value->>'hardwareId' AS hardware_id, d.value->'values' AS values_json,
       r.dataset_id, r.dataset_version, r.shift, r.source_file, r.source_sha256,
       r.source_row, r.transform_version
FROM source.robot_state_cleaned r, json_each(r.diagnostics, '$.statuses') d;

CREATE INDEX event_operation ON source.dispatch_events(operation_id);
CREATE INDEX raw_observed_at ON source.robot_state_raw(created_at);
CREATE INDEX cleaned_observed_at ON source.robot_state_cleaned(created_at);
