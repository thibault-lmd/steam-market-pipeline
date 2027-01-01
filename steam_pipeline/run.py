"""Runs the pipeline once: python -m steam_pipeline.run"""

import httpx
import psycopg

from .db import (
    close_run,
    connect,
    load_tracked_apps,
    log_error,
    open_run,
    upsert_game,
    upsert_player_count,
    upsert_price,
)
from .steam_client import extract_json, fetch_player_count
from .transform import parse_game, parse_price


def ingest_game(conn: psycopg.Connection, run_id: int, appid: int) -> None:
    """Fetch one game and save its details and price."""
    appdetails = extract_json(appid)
    if appdetails is None:
        raise LookupError(f"appid {appid} not found on Steam")

    game = parse_game(appdetails)
    price = parse_price(appdetails)

    upsert_game(conn, game)
    upsert_price(conn, run_id, price, game["is_free"])


def ingest_players(conn: psycopg.Connection, run_id: int, appid: int) -> None:
    """Fetch and save the player count of one game."""
    player_count = fetch_player_count(appid)
    if player_count is not None:
        upsert_player_count(conn, run_id, appid, player_count)


def save_error(conn: psycopg.Connection, run_id: int, appid: int, endpoint: str, e: Exception) -> None:
    """Cancel the current game and log its error."""
    conn.rollback()
    status = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else None
    log_error(conn, run_id, appid, endpoint, status, repr(e))
    conn.commit()
    print(f"{appid}: {endpoint} error - {e!r}")


def main() -> None:
    conn = connect()
    try:
        run_id = open_run(conn)
        processed = 0

        try:
            appids = load_tracked_apps(conn)

            for appid in appids:
                try:
                    ingest_game(conn, run_id, appid)
                    conn.commit()
                    processed += 1
                    print(f"{appid}: ok")
                except Exception as e:
                    # One bad game must not stop the run.
                    save_error(conn, run_id, appid, "appdetails", e)
                    continue

                # Separate step: the price is kept if this fails.
                try:
                    ingest_players(conn, run_id, appid)
                    conn.commit()
                except Exception as e:
                    save_error(conn, run_id, appid, "players", e)

            if processed == 0:
                raise RuntimeError("no game processed")

            close_run(conn, run_id, "success", processed)
            print(f"run {run_id}: {processed}/{len(appids)} games saved")

        except BaseException as e:
            # BaseException also covers Ctrl+C.
            conn.rollback()
            close_run(conn, run_id, "failed", processed, repr(e))
            raise
    finally:
        conn.close()


if __name__ == "__main__":
    main()
