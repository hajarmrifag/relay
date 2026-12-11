-- A denied start request is a dispatcher observation, not an execution retry.
SELECT e.shift, e.id AS event_id, e.created_at AS observed_at, e.operation_id,
       e.changes, e.meta_data,
       (e.meta_data->>'retry_count')::BIGINT AS reported_start_request_retry_count,
       (e.meta_data->>'max_retries')::BIGINT AS reported_max_start_retries,
       (e.meta_data->>'cooldown_seconds')::DOUBLE AS configured_cooldown_seconds,
       e.id AS _event_id, e.source_sha256 AS _event_sha256, e.source_row AS _event_row
FROM observations.analytical.events e
WHERE e.event_type='operation_start_denied' AND e.created_at<=?
ORDER BY e.created_at,e.source_file,e.source_row;
