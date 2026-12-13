-- Final snapshot comparison explicitly marked retrospective. No transition is inserted.
-- The cutoff bounds event evidence; the final snapshot is not historical truth at that cutoff.
WITH eligible AS (
    SELECT * FROM observations.analytical.events WHERE created_at<=?
), started AS (
    SELECT * FROM eligible WHERE event_type='operation_started'
)
SELECT o.shift,o.id AS operation_id,o.job_id,o.goal,o.outcome AS final_snapshot_outcome,
       s.created_at AS start_observed_at,
       'unknown: no terminal event observed by cutoff' AS historical_terminal_outcome,
       s.id AS _event_id,s.source_sha256 AS _event_sha256,s.source_row AS _event_row,
       o.id AS _operation_id,o.source_sha256 AS _operation_sha256,o.source_row AS _operation_row
FROM analytical.operations o JOIN started s ON o.id=s.operation_id AND o.shift=s.shift
WHERE NOT EXISTS (
    SELECT 1 FROM eligible e WHERE e.operation_id=o.id AND e.shift=o.shift
      AND e.event_type IN ('operation_completed','operation_failed')
)
ORDER BY s.created_at,s.source_file,s.source_row;
