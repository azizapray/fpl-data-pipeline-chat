
import argparse
import os
import sys

import psycopg
from dotenv import load_dotenv


load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]


def get_source_counts(conn, response_id):
    query = """
        SELECT
            jsonb_array_length(payload->'teams'),
            jsonb_array_length(payload->'element_types'),
            jsonb_array_length(payload->'elements')
        FROM raw_api_responses
        WHERE id = %s;
    """

    with conn.cursor() as cur:
        cur.execute(query, (response_id,))
        result = cur.fetchone()

    if result is None:
        raise ValueError(
            f"Raw response with ID {response_id} was not found."
        )

    return {
        "teams": result[0],
        "positions": result[1],
        "players": result[2],
    }

def get_source_ids(conn, response_id):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT payload
            FROM raw_api_responses
            WHERE id = %s;
            """,
            (response_id,),
        )
        result = cur.fetchone()

    if result is None:
        raise ValueError(
            f"Raw response with ID {response_id} was not found."
        )

    payload = result[0]

    source_keys = {
        "teams": "teams",
        "positions": "element_types",
        "players": "elements",
    }

    source_ids = {}

    for table, payload_key in source_keys.items():
        items = payload.get(payload_key)

        if not isinstance(items, list):
            raise ValueError(
                f"Invalid or missing '{payload_key}' "
                f"array in raw response {response_id}."
            )

        source_ids[table] = {
            item["id"] for item in items
        }

    return source_ids

def get_target_counts(conn):
    queries = {
        "teams": "SELECT COUNT(*) FROM teams;",
        "positions": "SELECT COUNT(*) FROM positions;",
        "players": "SELECT COUNT(*) FROM players;",
    }

    counts = {}

    with conn.cursor() as cur:
        for table, query in queries.items():
            cur.execute(query)
            counts[table] = cur.fetchone()[0]

    return counts

def get_target_ids(conn):
    queries = {
        "teams": "SELECT id FROM teams;",
        "positions": "SELECT id FROM positions;",
        "players": "SELECT id FROM players;",
    }

    target_ids = {}

    with conn.cursor() as cur:
        for table, query in queries.items():
            cur.execute(query)

            target_ids[table] = {
                row[0] for row in cur.fetchall()
            }

    return target_ids

def run_check(conn, name, query):
    with conn.cursor() as cur:
        cur.execute(query)
        result = cur.fetchone()[0]

    passed = result == 0
    status = "PASS" if passed else "FAIL"

    print(f"[{status}] {name}: {result}")

    return passed


def validate_reconciliation(source_counts, target_counts):
    print("SOURCE-TO-TARGET RECONCILIATION")

    results = []

    for table in ("teams", "positions", "players"):
        source = source_counts[table]
        target = target_counts[table]

        passed = source == target
        status = "PASS" if passed else "FAIL"

        print(
            f"[{status}] {table.title()}: "
            f"source={source}, target={target}"
        )

        results.append(passed)

    return results

def validate_id_reconciliation(source_ids, target_ids):
    print("\nEXACT ID RECONCILIATION")

    results = []

    for table in ("teams", "positions", "players"):
        source = source_ids[table]
        target = target_ids[table]

        missing_ids = source - target
        unexpected_ids = target - source

        passed = not missing_ids and not unexpected_ids
        status = "PASS" if passed else "FAIL"

        print(
            f"[{status}] {table.title()}: "
            f"source={len(source)}, target={len(target)}"
        )

        if missing_ids:
            print(f"  Missing IDs: {sorted(missing_ids)}")

        if unexpected_ids:
            print(f"  Unexpected IDs: {sorted(unexpected_ids)}")

        results.append(passed)

    return results

def validate_integrity(conn):
    print("\nDATA INTEGRITY CHECKS")

    checks = [
        (
            "Duplicate team IDs",
            """
            SELECT COUNT(*)
            FROM (
                SELECT id
                FROM teams
                GROUP BY id
                HAVING COUNT(*) > 1
            ) AS duplicates;
            """,
        ),
        (
            "Duplicate position IDs",
            """
            SELECT COUNT(*)
            FROM (
                SELECT id
                FROM positions
                GROUP BY id
                HAVING COUNT(*) > 1
            ) AS duplicates;
            """,
        ),
        (
            "Duplicate player IDs",
            """
            SELECT COUNT(*)
            FROM (
                SELECT id
                FROM players
                GROUP BY id
                HAVING COUNT(*) > 1
            ) AS duplicates;
            """,
        ),
        (
            "Null required player fields",
            """
            SELECT COUNT(*)
            FROM players
            WHERE web_name IS NULL
               OR team_id IS NULL
               OR position_id IS NULL
               OR now_cost IS NULL;
            """,
        ),
        (
            "Invalid team references",
            """
            SELECT COUNT(*)
            FROM players p
            LEFT JOIN teams t ON p.team_id = t.id
            WHERE t.id IS NULL;
            """,
        ),
        (
            "Invalid position references",
            """
            SELECT COUNT(*)
            FROM players p
            LEFT JOIN positions pos ON p.position_id = pos.id
            WHERE pos.id IS NULL;
            """,
        ),
        (
            "Invalid chance of playing values",
            """
            SELECT COUNT(*)
            FROM players
            WHERE chance_of_playing_next_round IS NOT NULL
              AND chance_of_playing_next_round NOT BETWEEN 0 AND 100;
            """,
        ),
    ]

    return [
        run_check(conn, name, query)
        for name, query in checks
    ]


def validate_data(response_id):
    print("Starting data quality validation...\n")

    with psycopg.connect(DATABASE_URL) as conn:
        source_counts = get_source_counts(conn, response_id)
        target_counts = get_target_counts(conn)

        reconciliation_results = validate_reconciliation(
            source_counts,
            target_counts,
        )

        source_ids = get_source_ids(conn, response_id)
        target_ids = get_target_ids(conn)

        id_reconciliation_results = validate_id_reconciliation(
            source_ids,
            target_ids,
        )

        integrity_results = validate_integrity(conn)

    results = (
        reconciliation_results
        + id_reconciliation_results
        + integrity_results
    )

    passed_count = sum(results)
    failed_count = len(results) - passed_count

    print("\nValidation completed.")
    print(f"Total checks: {len(results)}")
    print(f"Passed: {passed_count}")
    print(f"Failed: {failed_count}")

    if failed_count == 0:
        print("Result: ALL CHECKS PASSED")
        return 0

    print("Result: VALIDATION FAILED")
    return 1


def main():
    parser = argparse.ArgumentParser(
        description="Validate FPL structured data against a raw response."
    )

    parser.add_argument(
        "response_id",
        type=int,
        help="ID from raw_api_responses",
    )

    args = parser.parse_args()

    try:
        exit_code = validate_data(args.response_id)
    except (ValueError, psycopg.Error) as error:
        print(f"\nValidation could not be completed: {error}")
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
