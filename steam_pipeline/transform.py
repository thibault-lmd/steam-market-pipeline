"""Parser for the JSON file given by the Steam API, and gives readable lines for the database."""

from datetime import date
from decimal import Decimal

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

def parse_release_date(date_str: str | None, coming_soon: bool = False) -> date | None:
    """Parse the release date string from the Steam API into a date object."""

    if coming_soon or not date_str:
        return None

    words = date_str.replace(",", "").lower().split()
    if len(words) != 3:
        return None

    if words[0] in MONTHS:
        month, day = MONTHS[words[0]], words[1]
    elif words[1] in MONTHS:
        month, day = MONTHS[words[1]], words[0]
    else:
        return None

    try:
        return date(int(words[2]), month, int(day))
    except ValueError:
        # Non-numeric day/year, or an impossible date like 31 February.
        return None

def parse_game(appdetails: dict) -> dict:
    """Parse the game details from the Steam API into a dictionary for the database."""
    # Steam can send release_date: null.
    rel = appdetails.get("release_date") or {}

    game = {}
    game["appid"] = appdetails.get("steam_appid")
    game["name"] = appdetails.get("name")
    game["release_date"] = parse_release_date(rel.get("date"), rel.get("coming_soon", False))
    game["developers"] = appdetails.get("developers") or []
    game["publishers"] = appdetails.get("publishers") or []
    game["is_free"] = appdetails.get("is_free", False)

    return game

def parse_price(appdetails: dict) -> dict:
    """Parse the price details from the Steam API into a dictionary for the database."""
    price = {
        "appid": appdetails.get("steam_appid"),
        "initial_price": None,
        "final_price": None,
        "discount_percent": None,
        "currency": None,
    }

    # Free or unavailable games have no price_overview.
    overview = appdetails.get("price_overview")
    if not overview:
        return price

    # Steam sends prices in cents.
    price["initial_price"] = Decimal(overview["initial"]) / 100
    price["final_price"] = Decimal(overview["final"]) / 100
    price["discount_percent"] = overview["discount_percent"]
    price["currency"] = overview["currency"]
    return price
