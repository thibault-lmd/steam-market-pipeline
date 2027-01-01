"""Project settings, read from .env."""

import os
from pathlib import Path

from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(ENV_PATH)


# --- Database ---

# Required: crashes if missing.
DATABASE_URL = os.environ["DATABASE_URL"]


# --- Steam API ---

STEAM_STORE_BASE = "https://store.steampowered.com"
STEAM_API_BASE = "https://api.steampowered.com"
STEAMSPY_BASE = "https://steamspy.com"


# --- Collection ---

COUNTRY_CODE = os.getenv("STEAM_CC", "fr")                  # price region
LANGUAGE = os.getenv("STEAM_LANG", "english")               # text language
REQUEST_DELAY = float(os.getenv("REQUEST_DELAY", "1.5"))    # seconds between calls
API_DELAY = 0.2                                             # shorter: the Web API allows more calls
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "50"))             # games between commits
