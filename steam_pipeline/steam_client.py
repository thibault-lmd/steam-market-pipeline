"""HTTP calls to the Steam APIs. Returns raw JSON."""

import httpx
import time 

from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception 
from .config import API_DELAY, COUNTRY_CODE, LANGUAGE, STEAM_API_BASE, STEAM_STORE_BASE, STEAMSPY_BASE, REQUEST_DELAY


def _is_retryable(exception: Exception) -> bool:
    """Return True for temporary errors (network, 429, 5xx)."""
    if isinstance(exception, httpx.RequestError):
        return True
    if isinstance(exception, httpx.HTTPStatusError) and exception.response.status_code in {429, 500, 502, 503, 504}:
        return True
    return False

def extract_json(appid: int) -> dict | None:
    """Fetch the details of one game, or None if not found."""
    url = f"{STEAM_STORE_BASE}/api/appdetails"
    params = {"appids": appid, "cc": COUNTRY_CODE, "l": LANGUAGE}

    rjson = _get(url, params)
    entry = rjson[str(appid)]

    if not entry["success"]:
        return None

    return entry["data"]

def fetch_prices(appids: list[int]) -> dict[int, dict | None]:
    """Fetch the prices of several games in one call. None if no price."""
    url = f"{STEAM_STORE_BASE}/api/appdetails"
    params = {
        "appids": ",".join(str(appid) for appid in appids),
        "cc": COUNTRY_CODE,
        "l": LANGUAGE,
        "filters": "price_overview",
    }

    rjson = _get(url, params)

    prices = {}
    for appid in appids:
        # Steam skips unknown appids.
        entry = rjson.get(str(appid))
        if not entry or not entry.get("success") or not entry.get("data"):
            prices[appid] = None
        else:
            prices[appid] = entry["data"].get("price_overview")
    return prices

def fetch_reviews(appid: int) -> dict | None:
    """Fetch the review summary of one game."""
    url = f"{STEAM_STORE_BASE}/appreviews/{appid}"
    params = {"json": 1, "num_per_page": 0, "language": "all"}

    rjson = _get(url, params)

    if not rjson["success"]:
        return None

    return rjson["query_summary"]


def fetch_player_count(appid: int) -> int | None:
    """Fetch the current player count of one game."""
    url = f"{STEAM_API_BASE}/ISteamUserStats/GetNumberOfCurrentPlayers/v1/"
    params = {"appid": appid}

    try:
        rjson = _get(url, params, API_DELAY)
    except httpx.HTTPStatusError as e:
        if e.response.status_code == 404:
            return None
        raise
    
    response = rjson["response"]

    if response["result"] != 1:
        return None

    return response["player_count"]


def fetch_top_games() -> list[dict]:
    """Fetch the 1000 most owned games from SteamSpy."""
    rjson = _get(f"{STEAMSPY_BASE}/api.php", {"request": "all", "page": 0})
    return list(rjson.values())


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=4, max=10),
    retry=retry_if_exception(_is_retryable),
    # Keep the original error, with its status code.
    reraise=True,
)
def _get(url: str, params: dict, delay: float = REQUEST_DELAY) -> dict:
    time.sleep(delay)
    response = httpx.get(url, params=params)
    response.raise_for_status()

    payload = response.json()
    if not isinstance(payload, dict):
        # Steam sometimes answers `null` when we call too often.
        raise httpx.RequestError(
            f"expected a JSON object from {url}, got {type(payload).__name__}",
            request=response.request,
        )
    return payload
