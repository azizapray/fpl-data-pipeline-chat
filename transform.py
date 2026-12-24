
import argparse
import os

import psycopg
from dotenv import load_dotenv


load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]


def get_raw_response(conn, response_id):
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

    return result[0]


def upsert_teams(conn, teams):
    query = """
        INSERT INTO teams (id, name, short_name)
        VALUES (%s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            name = EXCLUDED.name,
            short_name = EXCLUDED.short_name;
    """

    rows = [
        (team["id"], team["name"], team["short_name"])
        for team in teams
    ]

    with conn.cursor() as cur:
        cur.executemany(query, rows)

    return len(rows)


def upsert_positions(conn, positions):
    query = """
        INSERT INTO positions (
            id,
            singular_name,
            singular_name_short
        )
        VALUES (%s, %s, %s)
        ON CONFLICT (id) DO UPDATE SET
            singular_name = EXCLUDED.singular_name,
            singular_name_short = EXCLUDED.singular_name_short;
    """

    rows = [
        (
            position["id"],
            position["singular_name"],
            position["singular_name_short"],
        )
        for position in positions
    ]

    with conn.cursor() as cur:
        cur.executemany(query, rows)

    return len(rows)


def upsert_players(conn, players):
    query = """
        INSERT INTO players (
            id,
            web_name,
            team_id,
            position_id,
            now_cost,
            total_points,
            form,
            expected_goals,
            expected_assists,
            chance_of_playing_next_round
        )
        VALUES (
            %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s
        )
        ON CONFLICT (id) DO UPDATE SET
            web_name = EXCLUDED.web_name,
            team_id = EXCLUDED.team_id,
            position_id = EXCLUDED.position_id,
            now_cost = EXCLUDED.now_cost,
            total_points = EXCLUDED.total_points,
            form = EXCLUDED.form,
            expected_goals = EXCLUDED.expected_goals,
            expected_assists = EXCLUDED.expected_assists,
            chance_of_playing_next_round =
                EXCLUDED.chance_of_playing_next_round;
    """

    rows = [
        (
            player["id"],
            player["web_name"],
            player["team"],
            player["element_type"],
            player["now_cost"],
            player["total_points"],
            player["form"],
            player["expected_goals"],
            player["expected_assists"],
            player["chance_of_playing_next_round"],
        )
        for player in players
    ]

    with conn.cursor() as cur:
        cur.executemany(query, rows)

    return len(rows)


def transform(response_id):
    print(f"Loading raw response ID {response_id}...")

    with psycopg.connect(DATABASE_URL) as conn:
        payload = get_raw_response(conn, response_id)

        teams = payload["teams"]
        positions = payload["element_types"]
        players = payload["elements"]

        print("Raw response loaded.")
        print(f"Teams: {len(teams)}")
        print(f"Positions: {len(positions)}")
        print(f"Players: {len(players)}")

        team_count = upsert_teams(conn, teams)
        position_count = upsert_positions(conn, positions)
        player_count = upsert_players(conn, players)

    print("\nTransformation completed successfully.")
    print(f"Teams upserted: {team_count}")
    print(f"Positions upserted: {position_count}")
    print(f"Players upserted: {player_count}")


def main():
    parser = argparse.ArgumentParser(
        description="Transform an FPL raw API response into structured tables."
    )

    parser.add_argument(
        "response_id",
        type=int,
        help="ID from raw_api_responses",
    )

    args = parser.parse_args()

    transform(args.response_id)


if __name__ == "__main__":
    main()
