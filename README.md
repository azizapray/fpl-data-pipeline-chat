# FPL Data Pipeline — V1

An end-to-end data pipeline built with Python and PostgreSQL to ingest Fantasy Premier League (FPL) API data, preserve raw JSON responses, transform selected entities into relational tables, and validate data quality.

**Status:** V1 implemented and tested successfully.

## Architecture

```text
FPL Public API
    |
    v
ingest_raw_api.py
    |
    v
PostgreSQL raw_api_responses (JSONB)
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
run_pipeline.py
```

## Tech stack

- Python
- HTTPX
- psycopg 3
- python-dotenv
- PostgreSQL 18
- JSONB
- SQL

## Features

- Fetches FPL bootstrap data over HTTP.
- Stores complete raw API responses in PostgreSQL JSONB.
- Transforms teams, positions, and players into relational tables.
- Uses primary keys, foreign keys, NOT NULL, and CHECK constraints.
- Uses `ON CONFLICT DO UPDATE` for repeatable transformations.
- Reconciles source and target row counts.
- Runs data integrity checks.
- Uses exit codes to communicate success and failure.
- Orchestrates all stages through one command.

## Run

Configure a local `.env` file with a PostgreSQL connection string:

```dotenv
DATABASE_URL=postgresql://USER:PASSWORD@HOST:PORT/DATABASE
```

Do not commit `.env` or credentials.

Then run:

```bash
python run_pipeline.py
```

## V1 results

At the time of the successful test:

| Metric | Result |
|---|---:|
| Players | 686 |
| Teams | 20 |
| Positions | 4 |
| Gameweeks in bootstrap payload | 38 |
| Validation checks | 10 passed |
| Transformation idempotency | Passed |
| Missing raw ID test | Exit code 1 |
| End-to-end pipeline | Exit code 0 |

Counts describe the tested payload and are not guaranteed to remain constant.

## Project files

```text
fpl-data-pipeline/
├── docs/
│   └── ingestion-history.md
├── ingest_raw.py          # Historical local-JSON prototype
├── ingest_raw_api.py      # Direct API ingestion
├── transform.py           # Raw JSONB to structured tables
├── validate_data.py       # Reconciliation and integrity checks
├── run_pipeline.py        # End-to-end orchestrator
├── requirements.txt
├── .env                   # Local secrets; do not commit
└── .gitignore
```

## Engineering decisions

- **Raw + structured layers:** preserve source payloads and support relational queries.
- **Manual SQL before Python automation:** understand the mapping before automating it.
- **UPSERT:** allow safe reruns for existing entity IDs.
- **Separation of concerns:** ingestion, transformation, validation, and orchestration are independent.
- **Exit codes:** make pipeline outcomes detectable by other programs.

## Known limitations and next steps

V1 reconciliation compares row counts, not exact source/target ID sets. Structured tables represent current state rather than historical snapshots. Retry policies, run-history logging, scheduling, and live gameweek ingestion are not yet implemented.

Planned improvements:
1. Exact source/target key-set reconciliation.
2. Pipeline execution logging and run metadata.
3. Retry/backoff and improved failure handling.
4. Historical player snapshots.
5. Live gameweek data ingestion.
6. Automated scheduling and monitoring.
7. Automated unit and integration tests.

## Responsible use

The FPL API is an undocumented/internal API and may change without notice. Use sensible request intervals, respect applicable terms and policies, and do not publish credentials or private account data. Review licensing and redistribution conditions before commercial use.

## Detailed documentation

See [`docs/ingestion-history.md`](docs/ingestion-history.md) for the complete step-by-step development history, technical decisions, tests, lessons learned, and V2 backlog.
