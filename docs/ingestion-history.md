# FPL Data Ingestion History

## V1 - Local JSON Ingestion

File: ingest_raw.py

Source:
- Local JSON file: /tmp/fpl-bootstrap.json

Process:
1. Read JSON file.
2. Parse JSON into Python object.
3. Connect to PostgreSQL.
4. Insert complete JSON payload into JSONB.

Purpose:
- Validate Python-to-PostgreSQL integration.
- Validate JSONB storage.
- Establish initial raw ingestion workflow.

## V2 - API Ingestion

File: ingest_raw_api.py

Source:
- FPL API
- Endpoint: /api/bootstrap-static/

Process:
1. Send HTTP GET request.
2. Receive JSON response.
3. Validate HTTP response.
4. Connect to PostgreSQL.
5. Insert complete JSON payload into JSONB.

Purpose:
- Automate raw data collection directly from API.
- Remove dependency on manually downloaded JSON files.

Data transformation is intentionally excluded.

### Implementation Result

Status: Successfully implemented and tested.

Dependencies:
- httpx
- psycopg
- python-dotenv

Test result:
- API request: Successful
- Players retrieved: 686
- Teams retrieved: 20
- Raw response ID: 3
- PostgreSQL JSONB insertion: Successful
- SQL verification: Successful

## Structured Transformation V1

Status: Successfully implemented and tested.

File:
- transform.py

Input:
- raw_api_responses.id = 3

Process:
- Retrieve raw JSONB payload from PostgreSQL.
- Extract teams, element_types, and elements.
- UPSERT data into structured tables.
- Use ON CONFLICT DO UPDATE for idempotency.

Test result:
- Teams processed: 20
- Positions processed: 4
- Players processed: 686

Database verification:
- teams: 20 rows
- positions: 4 rows
- players: 686 rows

Transformation: Successful.

## Data Quality Validation V1

Status: Successfully implemented and tested.

File:
- validate_data.py

Validation checks:
- Teams table is populated.
- Positions table is populated.
- Players table is populated.
- Duplicate team IDs.
- Duplicate position IDs.
- Duplicate player IDs.
- NULL required player fields.
- Invalid team references.
- Invalid position references.
- Invalid chance of playing values.

Test result:
- Total checks: 10
- Passed: 10
- Failed: 0

Result: ALL CHECKS PASSED.

## Data Quality Validation V2

Status: Successfully implemented and tested.

File:
- validate_data.py

Input:
- raw_api_responses.id = 3

New capabilities:
- Source-to-target reconciliation.
- Structured table row-count comparison.
- Command-line response ID argument.
- Exit code 0 when validation passes.
- Exit code 1 when validation fails.

Test result:
- Source teams: 20
- Target teams: 20
- Source positions: 4
- Target positions: 4
- Source players: 686
- Target players: 686
- Total checks: 10
- Passed: 10
- Failed: 0
- Exit code: 0

Result: ALL CHECKS PASSED.

## Pipeline Orchestration V1

Status: Successfully implemented and tested.

File:
- run_pipeline.py

Architecture:
- Direct Python function orchestration.
- Ingestion, transformation, and validation are executed sequentially.
- Raw response ID is passed between stages.
- Pipeline stops if an exception occurs or validation fails.

Execution:
python run_pipeline.py

Test result:
- API ingestion: Successful
- Raw response ID: 4
- Raw JSONB insertion: Successful
- Teams transformed: 20
- Positions transformed: 4
- Players transformed: 686
- Source-to-target reconciliation: Passed
- Data integrity checks: 7 passed
- Pipeline exit code: 0

Result: END-TO-END SUCCESS.
