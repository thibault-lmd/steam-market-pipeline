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
