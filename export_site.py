"""Exports the prices to docs/data.json for the website: python export_site.py"""

import json
from pathlib import Path

from steam_pipeline.db import connect, load_daily_prices, load_player_counts

OUT_PATH = Path(__file__).parent / "docs" / "data.json"


def build_games(rows: list[tuple]) -> list[dict]:
    """Group the rows by game. Keeps a day only if the price changed."""
    games = {}
    for appid, name, day, final, initial, discount, _currency in rows:
        game = games.setdefault(appid, {"appid": appid, "name": name, "last_seen": "", "prices": []})
        game["last_seen"] = day.isoformat()

        price = [float(final), float(initial), discount]
        if not game["prices"] or game["prices"][-1][1:] != price:
            game["prices"].append([day.isoformat(), *price])
    return list(games.values())


def main() -> None:
    with connect() as conn:
        rows = load_daily_prices(conn)
        players = load_player_counts(conn)
    if not rows:
        raise SystemExit("no price to export")

    games = build_games(rows)
    for game in games:
        game["players"] = players.get(game["appid"])

    days = [row[2].isoformat() for row in rows]
    data = {
        "first_day": min(days),
        "last_day": max(days),
        "currency": rows[0][6],
        "games": games,
    }
    OUT_PATH.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(data['games'])} games exported to {OUT_PATH}")


if __name__ == "__main__":
    main()
