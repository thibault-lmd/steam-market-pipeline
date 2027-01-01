"""Tests for export_site.py. No network, no database."""

from datetime import date
from decimal import Decimal

from export_site import build_games


def row(day: int, final: str, discount: int) -> tuple:
    return (1, "Game", date(2027, 1, day), Decimal(final), Decimal("20.00"), discount, "EUR")


def test_build_games_keeps_only_price_changes():
    games = build_games([row(1, "20.00", 0), row(2, "20.00", 0), row(3, "10.00", 50), row(4, "10.00", 50)])

    assert games == [{
        "appid": 1,
        "name": "Game",
        "last_seen": "2027-01-04",
        "prices": [["2027-01-01", 20.0, 20.0, 0], ["2027-01-03", 10.0, 20.0, 50]],
    }]
