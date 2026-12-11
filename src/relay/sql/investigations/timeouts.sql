-- Explicitly retrospective durations/context; the failure event must be observed by the cutoff.
SELECT e.shift, o.id AS operation_id, o.job_id, o.goal, o.state AS final_state,
       o.outcome AS final_outcome, o.termination_reason, o.retry_count,
       o.start_time, o.finish_time,
       date_diff('microsecond', o.start_time, o.finish_time) / 1000000.0 AS snapshot_elapsed_seconds,
       e.id AS failure_event_id, e.created_at AS failure_observed_at,
       e.id AS _event_id, e.source_sha256 AS _event_sha256, e.source_row AS _event_row,
       o.id AS _operation_id, o.source_sha256 AS _operation_sha256, o.source_row AS _operation_row,
       j.id AS _job_id, j.source_sha256 AS _job_sha256, j.source_row AS _job_row
FROM observations.analytical.events e
JOIN analytical.operations o ON e.operation_id=o.id AND e.shift=o.shift
JOIN analytical.jobs j ON o.job_id=j.id AND o.shift=j.shift
WHERE e.event_type='operation_failed' AND e.created_at<=?
  AND o.outcome='FAILURE' AND o.termination_reason='TIMEOUT'
ORDER BY e.created_at,e.source_file,e.source_row;
