"""Parser for the JSON file given by the Steam API, and gives readable lines for the database."""

from datetime import date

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
    """Parse the release date string from the Steam API into a date object.

    Returns None for anything unparseable rather than raising: Steam also sends
    "To be announced", "Q1 2026" and empty strings through this same field, and
    one odd game must not abort a whole run.

    The word order follows the store region - "18 May, 2015" with cc=fr,
    "May 18, 2015" with cc=us - so the month is found by name, not by position.
    """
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
    # `or {}`, not a get() default: Steam sends release_date: null, and a
    # default only covers the key being absent.
    rel = appdetails.get("release_date") or {}

    game = {}
    game["appid"] = appdetails.get("steam_appid")
    game["name"] = appdetails.get("name")
    game["release_date"] = parse_release_date(rel.get("date"), rel.get("coming_soon", False))
    game["developers"] = appdetails.get("developers") or []
    game["publishers"] = appdetails.get("publishers") or []
    game["is_free"] = appdetails.get("is_free", False)
    # No first_seen_at / last_updated_at: both are clock values, and Postgres
    # owns the clock (DEFAULT now() / SET last_updated_at = now() in db.py).
    return game
