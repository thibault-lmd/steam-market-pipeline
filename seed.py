"""Adds the first games to track. Safe to re-run."""

from steam_pipeline.db import add_tracked_app, connect, seed_game

# (appid, temporary name)
SEED_APPS = [
    (730, "Counter-Strike 2"),
    (570, "Dota 2"),
    (440, "Team Fortress 2"),
    (292030, "The Witcher 3: Wild Hunt"),
    (1245620, "Elden Ring"),
]


def main() -> None:
    conn = connect()
    try:
        for appid, name in SEED_APPS:
            seed_game(conn, appid, name)
            add_tracked_app(conn, appid, "manual")
        conn.commit()
        print(f"seeded {len(SEED_APPS)} apps into games/tracked_apps")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
