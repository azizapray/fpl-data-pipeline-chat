# FPL Data Pipeline — V2

An end-to-end data pipeline built with Python and PostgreSQL to ingest Fantasy Premier League (FPL) API data, preserve raw JSON responses, transform selected entities into relational tables, and validate data quality through count reconciliation, exact ID reconciliation, and integrity checks.

**Status:** V2 implemented. Positive, negative mismatch detection, and end-to-end tests passed.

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
- Reconciles exact source and target ID sets.
- Detects missing IDs and unexpected IDs.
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

## V2 results

V2 introduces exact source-to-target ID reconciliation.

The validator compares IDs extracted from the raw JSONB response
against IDs stored in the structured tables.

| Validation | Checks | Result |
|---|---:|---|
| Count reconciliation | 3 | Passed |
| Exact ID reconciliation | 3 | Passed |
| Data integrity | 7 | Passed |
| Total | 13 | Passed |

### Negative CLI test

A simulated integrity validation failure was used to verify CLI behavior.

| Metric | Result |
|---|---|
| Passed checks | 6 |
| Failed checks | 1 |
| Validation result | VALIDATION FAILED |
| Process exit code | 1 |

### Tested capabilities

- Exact source/target ID matching.
- Detection of missing IDs.
- Detection of unexpected IDs.
- Detection of mismatched IDs even when row counts are equal.
- CLI exit code 0 for successful validation.
- CLI exit code 1 for failed validation.
- End-to-end ingestion, transformation, and validation.

### Latest end-to-end test

| Metric | Result |
|---|---:|
| Raw response ID | 5 |
| Teams | 20 |
| Positions | 4 |
| Players | 686 |
| Validation checks | 13/13 passed |
| Pipeline exit code | 0 |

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

V2 validates the current structured data against a selected raw API response
using row-count reconciliation, exact ID reconciliation, and integrity checks.

Structured tables represent current state rather than historical snapshots.
Pipeline execution logging, retry policies, and automated test suites
are not yet implemented.

Planned improvements:

1. Pipeline execution logging and run metadata.
2. Error handling, retry, and timeout improvements.
3. Automated testing with Pytest.
4. Historical player snapshots.
5. Live gameweek data ingestion.
6. Automated scheduling and monitoring.

## Responsible use

The FPL API is an undocumented/internal API and may change without notice. Use sensible request intervals, respect applicable terms and policies, and do not publish credentials or private account data. Review licensing and redistribution conditions before commercial use.

## Detailed documentation

See [`docs/ingestion-history.md`](docs/ingestion-history.md) for the complete step-by-step development history, technical decisions, tests, lessons learned, and V2 backlog.
