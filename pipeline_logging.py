"""Database-backed execution logging for the FPL data pipeline."""

import os
from datetime import datetime, timezone

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

load_dotenv()
DATABASE_URL = os.environ["DATABASE_URL"]


CREATE_PIPELINE_RUNS_TABLE = """
CREATE TABLE IF NOT EXISTS pipeline_runs (
    id BIGSERIAL PRIMARY KEY,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    duration_ms BIGINT,
    status TEXT NOT NULL DEFAULT 'RUNNING'
        CHECK (status IN ('RUNNING', 'SUCCESS', 'FAILED')),
    raw_response_id BIGINT,
    error_type TEXT,
    error_message TEXT,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    CONSTRAINT pipeline_runs_completion_check CHECK (
        (status = 'RUNNING' AND finished_at IS NULL AND duration_ms IS NULL)
        OR
        (status IN ('SUCCESS', 'FAILED') AND finished_at IS NOT NULL
            AND duration_ms IS NOT NULL)
    )
);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_started_at
    ON pipeline_runs (started_at DESC);

CREATE INDEX IF NOT EXISTS idx_pipeline_runs_status
    ON pipeline_runs (status);
"""


def create_pipeline_runs_table():
    """Create the execution log table and indexes if they do not exist."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(CREATE_PIPELINE_RUNS_TABLE)


def start_pipeline_run(metadata=None):
    """Create a RUNNING record and return its ID and start timestamp."""
    create_pipeline_runs_table()

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO pipeline_runs (metadata)
                VALUES (%s)
                RETURNING id, started_at;
                """,
                (Jsonb(metadata or {}),),
            )
            run_id, started_at = cur.fetchone()

    return run_id, started_at


def finish_pipeline_run(
    run_id,
    status,
    started_at,
    raw_response_id=None,
    error=None,
    metadata=None,
):
    """Finalize a run as SUCCESS or FAILED."""
    if status not in {"SUCCESS", "FAILED"}:
        raise ValueError("Final status must be SUCCESS or FAILED.")

    finished_at = datetime.now(timezone.utc)
    duration_ms = max(
        0,
        int((finished_at - started_at).total_seconds() * 1000),
    )

    error_type = type(error).__name__ if error is not None else None
    error_message = str(error) if error is not None else None

    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE pipeline_runs
                SET finished_at = %s,
                    duration_ms = %s,
                    status = %s,
                    raw_response_id = %s,
                    error_type = %s,
                    error_message = %s,
                    metadata = metadata || %s
                WHERE id = %s AND status = 'RUNNING'
                RETURNING id;
                """,
                (
                    finished_at,
                    duration_ms,
                    status,
                    raw_response_id,
                    error_type,
                    error_message,
                    Jsonb(metadata or {}),
                    run_id,
                ),
            )
            updated = cur.fetchone()

    if updated is None:
        raise ValueError(
            f"Pipeline run {run_id} was not found or is already finalized."
        )

    return duration_ms
