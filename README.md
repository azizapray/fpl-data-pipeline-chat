# FPL Data Pipeline

An end-to-end data pipeline built with Python and PostgreSQL to ingest Fantasy Premier League (FPL) API data, preserve raw JSON responses, transform selected entities into relational tables, validate data quality, and record pipeline execution history.

**Current milestone:** V3 — Pipeline Execution Logging implemented and functionally verified.

## Architecture

```text
FPL Public API
    |
    v
ingest_raw_api.py
    |
    v
PostgreSQL: raw_api_responses (JSONB)
    |
    v
transform.py
    |
    v
teams | positions | players
    |
    v
validate_data.py
    |
    v
pipeline_runs (execution metadata)
    ^
    |
run_pipeline.py orchestrates the stages and updates the run status
```

## Tech stack

- Python
- HTTPX
- psycopg 3
- python-dotenv
- PostgreSQL 18
- JSONB
- SQL

## Current features

- Fetches FPL bootstrap data over HTTP.
- Stores complete raw API responses in PostgreSQL JSONB.
- Transforms teams, positions, and players into relational tables.
- Uses primary keys, foreign keys, NOT NULL, and CHECK constraints.
- Uses `ON CONFLICT DO UPDATE` for repeatable transformations.
- Reconciles source and target row counts and exact player/entity IDs.
- Runs data integrity checks.
- Uses process exit codes to communicate success and failure.
- Orchestrates ingestion, transformation, and validation through one command.
- Creates a `pipeline_runs` record for each execution.
- Tracks `RUNNING`, `SUCCESS`, and `FAILED` execution states.
- Records start/end timestamps, duration, raw response reference, error details, and stage metadata.

## Run

Configure a local `.env` file with a PostgreSQL connection string:

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/DATABASE
```

Do not commit `.env` or credentials.

Install dependencies and run:

```bash
pip install -r requirements.txt
python run_pipeline.py
```

## V1–V3 verification history

The values below are observations from specific test runs, not permanent expectations. The FPL API dataset changes over time.

| Milestone / test | Result |
|---|---|
| V1 initial payload | 686 players, 20 teams, 4 positions |
| V1 data validation | 10 checks passed |
| V1 transformation idempotency | Passed |
| V1 missing raw ID test | Exit code 1 as expected |
| V1 end-to-end pipeline | Exit code 0 |
| V2 exact source-to-target ID reconciliation | Implemented; 13 validation checks passed in later run |
| V3 successful pipeline execution | Run ID 1, `SUCCESS`, 629 ms, raw response ID 6 |
| V3 simulated pipeline failure | Run ID 2, `FAILED`, 4 ms, `RuntimeError` captured |

V3's failure test simulated an exception in the pipeline and verified that the pipeline run was finalized as `FAILED`. It did not test a failure of the logging database or logging code itself.

## Project structure

```text
fpl-data-pipeline/
├── docs/
│   ├── ingestion-history.md
│   └── v3-pipeline-execution-logging.md
├── ingest_raw.py
├── ingest_raw_api.py
├── pipeline_logging.py
├── transform.py
├── validate_data.py
├── run_pipeline.py
├── requirements.txt
├── .env                 # local secrets; do not commit
└── .gitignore
```

## Engineering decisions

- **Raw + structured layers:** preserve source payloads and support relational queries.
- **Manual SQL before Python automation:** understand the mapping before automating it.
- **UPSERT:** allow safe reruns for existing entity IDs.
- **Exact ID reconciliation:** compare actual source and target identifiers, not only row counts.
- **Separation of concerns:** ingestion, transformation, validation, logging, and orchestration have distinct responsibilities.
- **Execution logging:** preserve a durable record of each pipeline attempt for troubleshooting and operational visibility.
- **Exit codes:** make pipeline outcomes detectable by other programs.

## Known limitations and next steps

- Retry/backoff and explicit timeout policies are not implemented yet.
- A process terminated abruptly (for example, machine shutdown or forced kill) may leave a run in `RUNNING`; stale-run detection/reconciliation is not implemented.
- Logging failure handling is basic: if finalizing the run record fails, the original pipeline exception is re-raised and a message is printed.
- Historical player snapshots and live gameweek ingestion are separate future capabilities.
- Automated Pytest coverage is not yet implemented.

Planned improvements:

1. **V4 — Error handling, retry, and timeout.**
2. **V5 — Automated testing with Pytest.**
3. Historical player snapshots and incremental ingestion.
4. Live gameweek data ingestion.
5. Scheduling and monitoring.

## Responsible use

The FPL API is an undocumented/internal API and may change without notice. Use sensible request intervals, respect applicable terms and policies, and do not publish credentials or private account data. Review licensing and redistribution conditions before commercial use.

## Detailed documentation

- [`docs/ingestion-history.md`](docs/ingestion-history.md) — development history.
- [`docs/v3-pipeline-execution-logging.md`](docs/v3-pipeline-execution-logging.md) — V3 architecture, code walkthrough, beginner-friendly explanations, schema, and verification.
