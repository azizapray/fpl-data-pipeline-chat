import json
import os

import psycopg
from dotenv import load_dotenv
from psycopg.types.json import Jsonb

# Load database configuration from .env
load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]
JSON_FILE = "/tmp/fpl-bootstrap.json"
ENDPOINT = "/api/bootstrap-static/"

# Read raw JSON file
with open(JSON_FILE, "r", encoding="utf-8") as file:
    payload = json.load(file)

# Insert raw JSON into PostgreSQL
with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO raw_api_responses (endpoint, payload)
            VALUES (%s, %s)
            RETURNING id;
            """,
            (ENDPOINT, Jsonb(payload)),
        )

        response_id = cur.fetchone()[0]

print(f"Raw response inserted successfully. ID: {response_id}")
print(f"Players: {len(payload['elements'])}")
print(f"Teams: {len(payload['teams'])}")
