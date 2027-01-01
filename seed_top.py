"""Tracks the most owned paid games, up to TARGET."""

from steam_pipeline.db import add_tracked_app, connect, load_tracked_apps, seed_game
from steam_pipeline.steam_client import fetch_top_games

TARGET = 500


def main() -> None:
    conn = connect()
    try:
        tracked = set(load_tracked_apps(conn))
        missing = max(0, TARGET - len(tracked))

        # initialprice is a string, "0" for free games.
        new_games = [
            game for game in fetch_top_games()
            if game["appid"] not in tracked and int(game["initialprice"] or 0) > 0
        ][:missing]

        for game in new_games:
            seed_game(conn, game["appid"], game["name"])
            add_tracked_app(conn, game["appid"], "steamspy")
        conn.commit()

        print(f"{len(new_games)} games added, {len(load_tracked_apps(conn))} tracked")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
