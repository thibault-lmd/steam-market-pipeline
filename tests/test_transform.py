"""Tests for transform.py, run against the recorded fixtures: pytest

No network, no database - transform.py imports neither httpx nor psycopg,
which is the whole point of keeping it a pure module.
"""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from steam_pipeline.transform import parse_game, parse_price, parse_release_date

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def appdetails(appid: int) -> dict:
    """The `data` payload for one appid, as extract_json would return it."""
    return load(f"appdetails_{appid}")[str(appid)]["data"]


# --- parse_release_date ---------------------------------------------------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("18 May, 2015", date(2015, 5, 18)),    # cc=fr order, what our fixtures use
        ("May 18, 2015", date(2015, 5, 18)),    # cc=us order, same date
        ("21 Aug, 2012", date(2012, 8, 21)),
        ("3 September, 2007", date(2007, 9, 3)),
        ("To be announced", None),              # 3 words, so length alone won't reject it
        ("Q1 2026", None),
        ("2026", None),
        ("18 Foo, 2015", None),                 # unknown month name
        ("31 February, 2015", None),            # impossible date
        ("", None),
        (None, None),                           # Steam sends release_date: null
    ],
)
def test_parse_release_date(raw, expected):
    assert parse_release_date(raw) == expected


def test_coming_soon_wins_over_a_parseable_date():
    assert parse_release_date("18 May, 2015", coming_soon=True) is None


# --- parse_game ----------------------------------------------------------

def test_parse_game_from_fixture():
    game = parse_game(appdetails(292030))

    assert game["appid"] == 292030
    assert game["name"] == "The Witcher 3: Wild Hunt"
    assert game["release_date"] == date(2015, 5, 18)
    assert game["developers"] == ["CD PROJEKT RED"]
    assert game["publishers"] == ["CD PROJEKT RED"]
    assert game["is_free"] is False


def test_parse_game_free_to_play():
    game = parse_game(appdetails(730))

    assert game["appid"] == 730
    assert game["is_free"] is True
    assert game["release_date"] == date(2012, 8, 21)


def test_parse_game_emits_no_clock_values():
    """Postgres owns first_seen_at / last_updated_at, so transform must not send them."""
    game = parse_game(appdetails(292030))

    assert "first_seen_at" not in game
    assert "last_updated_at" not in game


def test_invalid_appid_fixture_has_no_data_to_parse():
    """extract_json returns None here, so parse_game is never reached."""
    entry = load("appdetails_invalid")["999999999"]

    assert entry["success"] is False
    assert "data" not in entry


@pytest.mark.parametrize(
    "payload",
    [
        {},                                 # nothing at all
        {"release_date": None},             # key present, value null
        {"release_date": {}},               # no date inside
        {"developers": None},               # key present, value null
    ],
)
def test_parse_game_survives_missing_fields(payload):
    game = parse_game(payload)

    assert game["release_date"] is None
    assert game["developers"] == []
    assert game["is_free"] is False


# --- parse_price ---------------------------------------------------------

def test_parse_price_paid_game():
    assert parse_price(appdetails(292030)) == {
        "appid": 292030,
        "initial_price": Decimal("29.99"),
        "final_price": Decimal("29.99"),
        "discount_percent": 0,
        "currency": "EUR",
    }


def test_parse_price_with_discount():
    price = parse_price({
        "steam_appid": 1,
        "price_overview": {"currency": "EUR", "initial": 3999, "final": 999, "discount_percent": 75},
    })

    assert price["initial_price"] == Decimal("39.99")
    assert price["final_price"] == Decimal("9.99")
    assert price["discount_percent"] == 75


def test_parse_price_free_game():
    assert parse_price(appdetails(730)) == {
        "appid": 730,
        "initial_price": None,
        "final_price": None,
        "discount_percent": None,
        "currency": None,
    }
