# V3 — Pipeline Execution Logging

**Status:** Implemented and functionally verified  
**Scope:** Record the outcome and basic metadata of each pipeline execution in PostgreSQL.

## 1. Why V3 exists

Before V3, the pipeline could ingest, transform, and validate data, but it did not keep a structured database record of each complete pipeline attempt.

That created an operational blind spot:

- How many times did the pipeline run?
- Which runs succeeded or failed?
- How long did a run take?
- Which raw API response belongs to a run?
- If a run failed, what exception was raised and during which stage?

V3 adds an execution-history table named `pipeline_runs`.

**Baby-language analogy:** imagine a small shop. Every time the shop opens for a shift, the owner writes in a logbook: start time, finish time, whether the shift went smoothly, and what went wrong. `pipeline_runs` is that logbook for the data pipeline.

It does not replace the actual data. It records what happened while the pipeline was processing the data.

## 2. What happens during one run?

```text
run_pipeline.py starts
        |
        v
Create pipeline_runs row: RUNNING
        |
        v
Fetch data from FPL API
        |
        v
Save raw response -> raw_response_id
        |
        v
Transform data
        |
        v
Validate data
        |
        +------------------------------+
        |                              |
        v                              v
Validation succeeds              An exception occurs
        |                              |
        v                              v
Update run as SUCCESS             Update run as FAILED
Store finish time                 Store finish time
Calculate duration                Calculate duration
Store raw_response_id             Store raw_response_id if available
Store completion metadata         Store error type/message + failed stage
        |                              |
        v                              v
Pipeline exits 0                  Pipeline exits 1
```

The run is first inserted as `RUNNING`. It is only finalized after the pipeline either completes successfully or enters the exception handler.

## 3. Files changed

### `pipeline_logging.py` — new module

This file owns the database operations for the execution log. Its responsibilities are deliberately separate from ingestion and transformation.

Main functions:

| Function | Responsibility |
|---|---|
| `create_pipeline_runs_table()` | Creates the table and indexes if they do not exist |
| `start_pipeline_run(metadata=None)` | Inserts a new `RUNNING` record and returns its ID and start timestamp |
| `finish_pipeline_run(...)` | Changes an active run to `SUCCESS` or `FAILED` and stores completion details |

**Baby language:** this is the person who manages the logbook. It knows how to open a new page and how to fill in the final result.

### `run_pipeline.py` — orchestrator updated

The pipeline orchestrator now imports:

```python
from pipeline_logging import finish_pipeline_run, start_pipeline_run
```

At the start of `run_pipeline()`, it creates a log entry:

```python
run_id, started_at = start_pipeline_run(
    metadata={"pipeline": "fpl_data_pipeline", "version": "V3"}
)
```

- `run_id` is the unique ID of this attempt.
- `started_at` is the timestamp used later to calculate duration.
- `metadata` is extra context about the pipeline name and version.

The code also initializes:

```python
response_id = None
current_stage = "ingestion"
```

Why?
- `response_id` starts as `None` because the API response has not been saved yet.
- `current_stage` tells the failure handler which stage was active when an error happened.

After raw ingestion succeeds, `response_id` is populated. The variable is then available to the success or failure logger.

Before transformation and validation, `current_stage` is updated. This gives the failure record useful context.

If validation returns a non-zero result, the orchestrator raises a `RuntimeError`. This ensures a failed validation is not accidentally recorded as a successful pipeline run.

When all stages pass, `finish_pipeline_run()` is called with `status="SUCCESS"`.

When an exception occurs, the `except` block calls `finish_pipeline_run()` with `status="FAILED"`, the exception object, and the failed stage. The exception is then raised again so the process still exits unsuccessfully.

**Baby language:** `run_pipeline.py` is the shift supervisor. It starts the shift, tells the logbook which stage is being worked on, and at the end says either “everything went well” or “we had a problem.”

## 4. Database design: `pipeline_runs`

The table is created automatically by `create_pipeline_runs_table()`.

| Column | Type | Meaning |
|---|---|---|
| `id` | BIGSERIAL PK | Unique execution/run ID |
| `started_at` | TIMESTAMPTZ | When the run started |
| `finished_at` | TIMESTAMPTZ | When the run finished; NULL while RUNNING |
| `duration_ms` | BIGINT | Duration in milliseconds; NULL while RUNNING |
| `status` | TEXT | `RUNNING`, `SUCCESS`, or `FAILED` |
| `raw_response_id` | BIGINT | Raw API response associated with the run, if available |
| `error_type` | TEXT | Exception class name for failed runs |
| `error_message` | TEXT | Exception message for failed runs |
| `metadata` | JSONB | Additional execution context, such as pipeline version and failed/completed stage |

### Why these constraints exist

**Status CHECK constraint**

Only `RUNNING`, `SUCCESS`, and `FAILED` are allowed. This prevents inconsistent labels such as `DONE`, `ERROR`, or `FINISH` from silently entering the table.

**Completion CHECK constraint**

- A `RUNNING` record must have no finish timestamp and no duration yet.
- A `SUCCESS` or `FAILED` record must have a finish timestamp and duration.

This makes the row's state internally consistent.

**Indexes**

- `idx_pipeline_runs_started_at` supports looking up recent runs.
- `idx_pipeline_runs_status` supports filtering by run status.

**Baby language:** constraints are like rules on a form. You cannot mark a shift as finished but leave the finish-time box empty. Indexes are like an index tab in a notebook, helping us find recent or failed runs faster.

## 5. How duration is calculated

`finish_pipeline_run()` gets the current UTC timestamp:

```python
finished_at = datetime.now(timezone.utc)
```

Then it subtracts the start timestamp:

```python
duration_ms = max(
    0,
    int((finished_at - started_at).total_seconds() * 1000),
)
```

The result is stored in milliseconds.

Example: if a run starts at 10:00:00.000 and ends at 10:00:00.629, the duration is approximately 629 ms.

`max(0, ...)` prevents a negative duration from being stored if the system clock behaves unexpectedly.

## 6. How failure details are captured

The logger extracts:

```python
error_type = type(error).__name__ if error is not None else None
error_message = str(error) if error is not None else None
```

For example, a simulated `RuntimeError("V3 simulated ingestion failure")` becomes:

- `error_type`: `RuntimeError`
- `error_message`: `V3 simulated ingestion failure`

The `metadata` JSONB field records the stage, for example:

```json
{"failed_stage": "ingestion"}
```

A successful run can store:

```json
{"completed_stage": "validation"}
```

The `metadata` field is JSONB so additional structured information can be added later without needing a new column for every small metadata field.

## 7. Why `UPDATE ... WHERE status = 'RUNNING'`?

The final update includes:

```sql
WHERE id = %s AND status = 'RUNNING'
RETURNING id;
```

This means only an existing, still-active run can be finalized.

If the run ID does not exist or has already been finalized, no row is returned. The function then raises a `ValueError`.

**Baby language:** once the logbook page is closed, we should not be able to close it again or rewrite its final status by accident.

## 8. Verification performed

The implementation was verified using one successful pipeline run and one simulated pipeline exception.

| Scenario | Run ID | Status | Duration | Evidence |
|---|---:|---|---:|---|
| Successful execution | 1 | `SUCCESS` | 629 ms | Database row showed finish time and raw response ID 6 |
| Simulated pipeline failure | 2 | `FAILED` | 4 ms | Database row showed `RuntimeError` and the simulated error message |

The success run also completed the existing data validation with 13/13 checks passed.

The failure test raised a `RuntimeError` from the pipeline execution path and verified that the exception was captured in `pipeline_runs`. It did **not** simulate a database outage or a failure inside `finish_pipeline_run()`.

## 9. Useful SQL for inspecting execution history

### View recent runs

```sql
SELECT
    id,
    status,
    started_at,
    finished_at,
    duration_ms,
    raw_response_id,
    error_type,
    error_message,
    metadata
FROM pipeline_runs
ORDER BY started_at DESC;
```

### View only failed runs

```sql
SELECT
    id,
    started_at,
    duration_ms,
    error_type,
    error_message,
    metadata->>'failed_stage' AS failed_stage
FROM pipeline_runs
WHERE status = 'FAILED'
ORDER BY started_at DESC;
```

### Count executions by status

```sql
SELECT
    status,
    COUNT(*) AS total_runs
FROM pipeline_runs
GROUP BY status
ORDER BY status;
```

## 10. Learning recap — what should you understand?

By the end of V3, you should be able to explain these ideas in your own words:

1. **Execution logging:** keeping a durable record of what happened during each pipeline attempt.
2. **Orchestration:** coordinating ingestion, transformation, validation, and logging.
3. **Lifecycle/status:** a run starts as `RUNNING` and ends as `SUCCESS` or `FAILED`.
4. **Exception handling:** catching an error to record it, then re-raising it so the program still reports failure.
5. **Execution metadata:** extra structured context about a run, stored here as JSONB.
6. **Duration measurement:** subtracting the start timestamp from the finish timestamp.
7. **Database constraints:** enforcing valid states and preventing incomplete final records.
8. **Separation of concerns:** keeping database logging functions in their own module rather than mixing them into transformation logic.

A useful way to check your understanding is to explain why the run record must be created before ingestion begins, and why the original exception is raised again after the failure is logged.

## 11. Known limitations

V3 is complete for its agreed functional scope, but it is not a complete production monitoring system.

- A hard process termination can leave a row in `RUNNING`.
- There is no stale-run detection or automatic recovery.
- There is no retry/backoff or explicit timeout policy yet.
- If the logging database itself is unavailable, the pipeline cannot guarantee that its failure is recorded.
- Error messages are stored as text; sensitive values must not be included in exception messages.

These are candidates for later hardening, not reasons to keep V3 open.

## 12. Next milestone

**V4 — Error Handling, Retry & Timeout**

V4 will improve how the pipeline behaves when network requests or other operations fail temporarily or take too long. V3 tells us that a run failed; V4 will make the pipeline more resilient to certain failures.
