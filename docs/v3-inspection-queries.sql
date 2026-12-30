-- V3: Pipeline execution logging inspection queries

-- 1. Recent pipeline executions
SELECT
    id, status, started_at, finished_at, duration_ms,
    raw_response_id, error_type, error_message, metadata
FROM pipeline_runs
ORDER BY started_at DESC;

-- 2. Failed executions and their failed stage
SELECT
    id, started_at, duration_ms, error_type, error_message,
    metadata->>'failed_stage' AS failed_stage
FROM pipeline_runs
WHERE status = 'FAILED'
ORDER BY started_at DESC;

-- 3. Execution counts by status
SELECT status, COUNT(*) AS total_runs
FROM pipeline_runs
GROUP BY status
ORDER BY status;
