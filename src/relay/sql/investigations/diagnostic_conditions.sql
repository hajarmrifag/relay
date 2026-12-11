-- Individual reported conditions, not independent incidents or physical fault ground truth.
-- {variant} is substituted only from the closed raw/cleaned enum, never user SQL.
SELECT d.shift,d.observation_id,d.observed_at,d.diagnostic_index,d.name,d.level,d.message,
       d.observation_id AS _robot_id, d.source_sha256 AS _robot_sha256,
       d.source_row AS _robot_row,
       'diagnostics.statuses[' || d.diagnostic_index || ']' AS _fragment
FROM observations.analytical.diagnostics_{variant} d
WHERE d.observed_at<=? AND d.level<>'Ok'
  AND d.name IN ('/Network/MQTT client','/System/Clock','/Navigation/Robot Stuck')
ORDER BY d.observed_at,d.source_file,d.source_row,d.diagnostic_index;
