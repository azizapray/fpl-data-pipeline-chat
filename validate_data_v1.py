
import os

import psycopg
from dotenv import load_dotenv


load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]


def run_check(conn, name, query):
    with conn.cursor() as cur:
        cur.execute(query)
        result = cur.fetchone()[0]

    passed = result == 0

    status = "PASS" if passed else "FAIL"

    print(f"[{status}] {name}: {result}")

    return passed


def validate_data():
    print("Starting data quality validation...\n")

    checks = [
        (
            "Empty teams table",
            """
            SELECT CASE WHEN COUNT(*) = 0 THEN 1 ELSE 0 END
            FROM teams;
            """,
        ),
        (
            "Empty positions table",
            """
            SELECT CASE WHEN COUNT(*) = 0 THEN 1 ELSE 0 END
            FROM positions;
            """,
        ),
        (
            "Empty players table",
            """
            SELECT CASE WHEN COUNT(*) = 0 THEN 1 ELSE 0 END
            FROM players;
            """,
        ),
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

    with psycopg.connect(DATABASE_URL) as conn:
        results = [
            run_check(conn, name, query)
            for name, query in checks
        ]

    print("\nData quality validation completed.")

    if all(results):
        print("Result: ALL CHECKS PASSED")
    else:
        print("Result: SOME CHECKS FAILED")


if __name__ == "__main__":
    validate_data()
