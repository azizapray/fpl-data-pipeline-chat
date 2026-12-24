# FPL Data Pipeline — V1
## End-to-End Ingestion, Transformation, and Validation

**Project:** Web Scraping & Data Pipeline Toolkit  
**Case study:** Fantasy Premier League (FPL) public API  
**Milestone:** V1 — End-to-end orchestration  
**Status:** Implemented and tested successfully  
**Environment:** WSL2 Ubuntu, Python virtual environment, PostgreSQL 18  
**Milestone date:** 24 December 2026

---

## 1. Project overview

This project builds a small end-to-end data pipeline using publicly accessible Fantasy Premier League (FPL) API data.

The goal of V1 was to retrieve the FPL bootstrap payload, preserve the original response in PostgreSQL, transform selected entities into relational tables, validate the result, and run the stages through one command.

The work was deliberately incremental:

1. Explore and profile the API.
2. Set up PostgreSQL and a raw JSONB table.
3. Ingest a local JSON file.
4. Fetch directly from the API.
5. Design relational tables.
6. Transform JSONB into tables with SQL.
7. Automate transformation in Python.
8. Add data-quality checks.
9. Add source-to-target row-count reconciliation.
10. Orchestrate the stages.

The learning approach was to understand each step manually before automating it.

## 2. Objectives and scope

### V1 objectives

- Fetch FPL bootstrap data.
- Preserve the complete payload in PostgreSQL JSONB.
- Create structured tables for teams, positions, and players.
- Make transformations repeatable through UPSERT.
- Validate basic integrity and source-to-target row counts.
- Run ingestion, transformation, and validation through one command.
- Keep each stage's responsibility separate.

### Not included in V1

- Exact source/target ID-set reconciliation.
- Historical player price/points snapshots.
- Live gameweek-point ingestion.
- Automated scheduling.
- Retry/backoff policies.
- Pipeline execution audit table or monitoring.
- Production deployment.

## 3. Data source and exploration

Endpoint:

`https://fantasy.premierleague.com/api/bootstrap-static/`

This is a community-used, undocumented/internal API endpoint, not a formally versioned public API contract. Its response shape and availability may change.

Important top-level JSON keys:

| Key | Meaning |
|---|---|
| `elements` | Player records |
| `teams` | Club reference data |
| `events` | Gameweek information |
| `element_types` | Player positions |
| `element_stats` | Statistical field definitions |
| `game_settings` | Game configuration |

Observed payload during V1:

| Entity | Count |
|---|---:|
| Players | 686 |
| Teams | 20 |
| Gameweeks | 38 |
| Positions | 4 |

Initial profiling found 686 unique player IDs, no duplicate player IDs, no invalid team/position references, and no null `web_name` values.

Some numeric-looking source fields were strings, including `form`, `expected_goals`, `expected_assists`, `influence`, `creativity`, `threat`, and `ict_index`. Decimal metrics were mapped to PostgreSQL `NUMERIC`. Several source attributes were nullable, so the schema had to distinguish required fields from optional values.

Example manual download:

```bash
curl -sS \
  -H "User-Agent: Mozilla/5.0" \
  "https://fantasy.premierleague.com/api/bootstrap-static/" \
  -o /tmp/fpl-bootstrap.json
```

## 4. Technology stack

| Technology | Purpose |
|---|---|
| Python | Ingestion, transformation, validation, orchestration |
| HTTPX | HTTP API requests |
| psycopg 3 | PostgreSQL connectivity |
| python-dotenv | Environment configuration |
| PostgreSQL 18 | Raw and structured storage |
| JSONB | Raw source preservation |
| SQL | Schema, extraction, UPSERT, verification |
| WSL2 Ubuntu | Development environment |
| Git/GitHub | Version control and portfolio |

Database credentials are configured outside source code. `.env` must not be committed.

## 5. Architecture

```text
FPL Public API
     |
     v
ingest_raw_api.py
  fetch_data()
  save_raw_response()
     |
     v
PostgreSQL: raw_api_responses (JSONB)
     |
     v
transform.py
  get_raw_response()
  upsert_teams()
  upsert_positions()
  upsert_players()
     |
     v
PostgreSQL structured tables
  teams | positions | players
     |
     v
validate_data.py
  row-count reconciliation
  integrity checks
     |
     v
run_pipeline.py
  sequential orchestration
```

### Design choice: raw + structured layers

The selected architecture was **Raw JSON + structured tables**.

The raw layer preserves the complete API payload. The structured layer contains selected, typed relational fields.

Reasons:
- Retain the source snapshot for reprocessing.
- Allow transformation logic to evolve without another API fetch.
- Make relational analysis easier.
- Separate source capture from data modelling.
- Use a raw response ID to identify the input snapshot.

The V1 structured tables represent current state, not historical snapshots.

## 6. Step-by-step implementation history

### Step 1 — Manual API download and exploration

The bootstrap response was downloaded to `/tmp/fpl-bootstrap.json` and inspected with Python.

This established the JSON structure, record counts, field types, nullable attributes, and relationships. Player records referred to teams and positions by IDs.

**Learning:** profile the source before designing the schema. Do not assume field types, nullability, or relationships.

### Step 2 — PostgreSQL setup

Database: `fpl_data_pipeline`

Raw table:

```sql
CREATE TABLE raw_api_responses (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    endpoint TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    payload JSONB NOT NULL
);
```

The application role and connection were configured and tested through `psql`.

**Learning:** keep credentials outside code, use an application role, and grant only the permissions required.

### Step 3 — Raw ingestion V1: local JSON

File: `ingest_raw.py`

The first prototype:
1. Opened `/tmp/fpl-bootstrap.json`.
2. Parsed it using Python's `json` module.
3. Connected to PostgreSQL with psycopg.
4. Inserted the payload into `raw_api_responses`.
5. Printed the generated ID.

The FPL payload was inserted as raw response ID `2` (ID `1` was an earlier test insert).

This file was intentionally preserved as a historical implementation of local-file ingestion.

**Learning:** start with a local file to understand JSON parsing and JSONB persistence before adding HTTP complexity.

### Step 4 — Raw ingestion V2: direct API

File: `ingest_raw_api.py`

The next implementation used HTTPX.

Responsibilities:
- `fetch_data()` sends the GET request, uses a timeout and User-Agent, checks the HTTP response, and returns parsed JSON.
- `save_raw_response(payload)` inserts JSONB and returns the generated response ID.
- `main()` coordinates standalone execution.

The implementation uses `response.raise_for_status()`, `Jsonb(payload)`, and `DATABASE_URL` loaded from environment configuration.

Successful run:

```text
Fetching data from FPL API...
API request successful.
Players: 686
Teams: 20
Raw response saved. ID: 3
```

The database record was independently queried. It contained an object payload with 686 players, 20 teams, and 38 gameweeks.

**Learning:** verify both the HTTP request and the persisted database record.

### Step 5 — Structured relational schema

The initial model contained three tables.

#### teams

```sql
CREATE TABLE teams (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    short_name VARCHAR(3) NOT NULL
);
```

#### positions

```sql
CREATE TABLE positions (
    id INTEGER PRIMARY KEY,
    singular_name TEXT NOT NULL,
    singular_name_short VARCHAR(3) NOT NULL
);
```

#### players

```sql
CREATE TABLE players (
    id INTEGER PRIMARY KEY,
    web_name TEXT NOT NULL,
    team_id INTEGER NOT NULL,
    position_id INTEGER NOT NULL,
    now_cost INTEGER,
    total_points INTEGER,
    form NUMERIC(10, 3),
    expected_goals NUMERIC(10, 3),
    expected_assists NUMERIC(10, 3),
    chance_of_playing_next_round SMALLINT,
    CONSTRAINT fk_player_team
        FOREIGN KEY (team_id) REFERENCES teams(id),
    CONSTRAINT fk_player_position
        FOREIGN KEY (position_id) REFERENCES positions(id),
    CONSTRAINT chk_chance_of_playing
        CHECK (
            chance_of_playing_next_round IS NULL
            OR chance_of_playing_next_round BETWEEN 0 AND 100
        )
);
```

Design decisions:
- Primary keys identify each entity.
- Foreign keys link players to teams and positions.
- Required fields use `NOT NULL`.
- Optional source values can remain nullable.
- Decimal metrics use `NUMERIC(10, 3)`.
- Chance of playing is constrained to 0–100 when present.
- Only a useful subset of source attributes was modelled initially.

**Learning:** use relational constraints to express data rules in the database and start with a focused schema.

### Step 6 — Manual SQL transformation

PostgreSQL `jsonb_to_recordset()` was used to turn JSON arrays into rows and insert them into the structured tables.

Initial loaded counts:

| Table | Rows |
|---|---:|
| teams | 20 |
| positions | 4 |
| players | 686 |

**Why manual SQL first:** it made the mapping from JSON fields to relational columns explicit before automating it.

### Step 7 — Idempotent UPSERT

The SQL transformation was enhanced with:

```sql
ON CONFLICT (id) DO UPDATE SET ...
```

This means:
- Insert a row if the ID does not exist.
- Update the existing row if the ID already exists.
- Avoid duplicate entity rows on reruns.

UPSERT was applied to all three tables. Re-running the SQL left counts at 20 teams, 4 positions, and 686 players.

**Learning:** transformations should be safe to rerun. Idempotency supports retries and reprocessing.

### Step 8 — Manual structured-data verification

The tables were checked using joins, null checks, and aggregate queries.

Observed summary:

| Metric | Value |
|---|---:|
| Players | 686 |
| Minimum `now_cost` | 38 |
| Maximum `now_cost` | 159 |
| Average `now_cost` | 50.09 |
| Minimum `total_points` | 0 |
| Maximum `total_points` | 114 |
| Average `total_points` | 21.34 |

FPL `now_cost` is expressed in £0.1m units. A value of `50` means £5.0m, not £50m.

**Learning:** row counts alone are not enough. Inspect relationships and distributions to build confidence in field mapping.

### Step 9 — Python transformation V1

File: `transform.py`

The script accepts a raw response ID:

```bash
python transform.py 3
```

Main functions:
- `get_raw_response(conn, response_id)` retrieves one JSONB payload.
- `upsert_teams(conn, teams)` maps and UPSERTs teams.
- `upsert_positions(conn, positions)` maps and UPSERTs positions.
- `upsert_players(conn, players)` maps and UPSERTs players.
- `transform(response_id)` coordinates the work.
- `main()` parses the command-line argument.

Important mappings:

| API field | Structured column |
|---|---|
| `elements[].team` | `players.team_id` |
| `elements[].element_type` | `players.position_id` |
| `elements[].now_cost` | `players.now_cost` |
| `elements[].total_points` | `players.total_points` |

The database connection context commits on success and rolls back if an exception occurs.

Successful execution for ID `3` processed 20 teams, 4 positions, and 686 players. A SQL query independently confirmed the table counts.

### Step 10 — Idempotency test

The same command was run again:

```bash
python transform.py 3
```

Counts remained 20 teams, 4 positions, and 686 players.

**Result:** transformation idempotency passed.

**Learning:** test reruns explicitly; a successful first run does not prove idempotency.

### Step 11 — Data Quality Validation V1

File: `validate_data.py`

The validator reads data and reports results; it does not repair or mutate the database.

Ten checks:
1. Teams table is populated.
2. Positions table is populated.
3. Players table is populated.
4. Duplicate team IDs.
5. Duplicate position IDs.
6. Duplicate player IDs.
7. Null required player fields.
8. Invalid team references.
9. Invalid position references.
10. Invalid chance-of-playing values.

All ten checks passed.

**Learning:** keep validation read-only. Report defects rather than silently changing data.

### Step 12 — Data Quality Validation V2

The validator was enhanced to accept a raw response ID:

```bash
python validate_data.py 3
```

It compares raw JSON array lengths with the structured table row counts:
- `teams` array vs `teams` table.
- `element_types` array vs `positions` table.
- `elements` array vs `players` table.

It retains the seven integrity checks, for ten total checks.

Successful output included:
- Teams source 20, target 20.
- Positions source 4, target 4.
- Players source 686, target 686.
- Ten checks passed, zero failed.

The validator returns:
- Exit code `0` on success.
- Exit code `1` on validation failure or when the requested raw response cannot be found.

A missing ID was tested:

```bash
python validate_data.py 999999
echo $?
```

Observed result: a clear "raw response not found" message and exit code `1`.

**Known limitation:** this version compares counts, not exact source and target ID sets or every field value. Equal counts do not guarantee identical records.

### Step 13 — Pipeline Orchestration V1

File: `run_pipeline.py`

The orchestrator imports and calls functions directly:

```python
from ingest_raw_api import fetch_data, save_raw_response
from transform import transform
from validate_data import validate_data
```

Sequence:
1. Fetch API data.
2. Save raw response and capture its generated ID.
3. Pass that ID to `transform(response_id)`.
4. Pass the same ID to `validate_data(response_id)`.
5. Report success only if validation returns `0`.
6. Return exit code `1` on an exception or validation failure.

This uses direct Python function orchestration rather than subprocess calls. The raw response ID is passed directly; terminal output does not need to be parsed.

Run:

```bash
python run_pipeline.py
```

Successful end-to-end run created raw response ID `4`, transformed 20 teams, 4 positions, and 686 players, passed all ten validation checks, and returned shell exit code `0`.

**Learning:** an orchestrator coordinates components; it should not duplicate their business logic. Passing the same raw response ID through the stages makes the run traceable.

## 7. Final V1 file layout

```text
fpl-data-pipeline/
├── docs/
│   └── ingestion-history.md
├── .env
├── .gitignore
├── ingest_raw.py
├── ingest_raw_api.py
├── transform.py
├── validate_data.py
├── run_pipeline.py
└── requirements.txt
```

The actual repository may contain additional files. `.env` must remain untracked. `ingest_raw.py` is retained as a historical local-file prototype.

## 8. V1 test summary

| Test | Result |
|---|---|
| Direct API request | Passed |
| Raw JSONB insertion | Passed |
| SQL verification of raw response | 686 players, 20 teams, 38 gameweeks |
| Structured transformation | 20 teams, 4 positions, 686 players |
| Structured table SQL verification | Passed |
| Transformation rerun/idempotency | Passed |
| Data Quality Validation V1 | 10 checks passed |
| Data Quality Validation V2 | 10 checks passed |
| Missing raw response ID | Graceful failure, exit code 1 |
| End-to-end orchestration | Passed, exit code 0 |

## 9. Technical decisions and lessons

### Raw + structured storage
Preserve the complete source payload while making selected data available relationally. Raw data can be reprocessed if transformation logic changes.

### Manual SQL before Python
Understand the JSON-to-relational mapping before automating it. This made the transformation logic easier to reason about.

### Idempotent transformation
UPSERT allows the same entity IDs to be processed repeatedly without duplicate rows.

### Database constraints
Primary keys, foreign keys, NOT NULL, and CHECK constraints protect the structured layer. Some validator checks overlap with database constraints; they remain useful as explicit diagnostics.

### Separate responsibilities
Ingestion, transformation, validation, and orchestration have distinct roles and files.

### Exit codes
Automation needs machine-readable success/failure signals. A printed error with exit code `0` could mislead downstream automation.

### Count reconciliation is not full reconciliation
Matching row counts are a useful first check, but exact key-set comparison and field-level checks are stronger.

### API schema can change
Treat the API payload as external input. Handle nullable fields and validate assumptions because the API is undocumented and not guaranteed to remain stable.

## 10. Known limitations

1. Reconciliation compares row counts, not exact ID sets.
2. Structured tables represent current state, not historical snapshots.
3. UPSERT does not remove records that disappear from the source.
4. No pipeline-run audit table or execution history.
5. No retry/backoff strategy.
6. No automated scheduling.
7. Validation covers only the initial selected fields and rules.
8. Not deployed as a production service.
9. The API may change without notice.
10. Live gameweek data is not included in V1.

## 11. V2 backlog

Recommended sequence:
1. Compare exact source and target ID sets.
2. Add pipeline execution logging: run ID, response ID, timestamps, stage status, counts, and errors.
3. Add controlled retries and clearer error categories.
4. Add historical player snapshots for prices and statistics.
5. Explore live gameweek ingestion.
6. Add scheduling after request cadence and freshness needs are understood.
7. Add automated unit and integration tests.
8. Add operational monitoring and data-freshness visibility.

V2 should build on V1 rather than overwrite its learning history.

## 12. GitHub portfolio summary

**Short description**

Built an end-to-end Python and PostgreSQL data pipeline that ingests FPL API data, preserves raw JSONB snapshots, transforms teams, positions, and players into relational tables using idempotent UPSERTs, and validates source-to-target row counts and data integrity.

**Demonstrated skills**
- REST API ingestion with HTTPX.
- PostgreSQL JSONB storage.
- Relational schema design and constraints.
- JSON-to-relational transformation.
- Idempotent UPSERT.
- Data quality validation.
- Source-to-target reconciliation.
- Python orchestration.
- Error handling and exit codes.
- Incremental, documented development.

**Portfolio narrative**

"I built this project incrementally to understand the full lifecycle of a data pipeline. I first inspected and profiled the API payload, then designed a raw JSONB layer and relational tables in PostgreSQL. I validated the transformation manually with SQL before automating it in Python. Finally, I implemented idempotent UPSERTs, source-to-target reconciliation, integrity checks, and a lightweight orchestrator. The result is a repeatable end-to-end pipeline with clear separation of responsibilities and a documented improvement backlog."

## 13. Responsible API use

- Use endpoints only for permitted purposes.
- Respect applicable terms and policies.
- Avoid excessive polling; cache data and use sensible request intervals.
- Do not assume the API is a supported or guaranteed contract.
- Never commit credentials, cookies, tokens, or private account data.
- Review licensing and redistribution conditions before publishing datasets or commercial use.

## 14. References

- FPL API base: `https://fantasy.premierleague.com/api/`
- Bootstrap endpoint: `https://fantasy.premierleague.com/api/bootstrap-static/`
- Community-maintained endpoint reference: https://github.com/mcclowes/fpl-oas
- API usage notes and caveats: https://oas-official.whatthefpl.com/docs/using-the-api

---

**V1 conclusion:** API exploration and manual SQL evolved into a working single-command ingestion → transformation → validation pipeline. V1 establishes the foundation; exact reconciliation, history, live data, observability, and scheduling remain future work.
