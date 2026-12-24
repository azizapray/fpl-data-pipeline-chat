import os

import httpx
import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]

API_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"


def fetch_data():
    response = httpx.get(
        API_URL,
        timeout=30.0,
        headers={"User-Agent": "FPL-Data-Pipeline/1.0"},
    )

    response.raise_for_status()

    return response.json()


def save_raw_response(payload):
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO raw_api_responses (endpoint, payload)
                VALUES (%s, %s)
                RETURNING id;
                """,
                ("/api/bootstrap-static/", Jsonb(payload)),
            )

            return cur.fetchone()[0]


def main():
    print("Fetching data from FPL API...")

    payload = fetch_data()

    print("API request successful.")
    print(f"Players: {len(payload['elements'])}")
    print(f"Teams: {len(payload['teams'])}")

    response_id = save_raw_response(payload)

    print(f"Raw response saved. ID: {response_id}")


if __name__ == "__main__":
    main()
