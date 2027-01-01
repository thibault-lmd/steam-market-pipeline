# Steam Market Pipeline

Collects the prices and player counts of 500 Steam games every day, stores them in PostgreSQL and shows them on a website.

**Website: https://thibault-lmd.github.io/steam-market-pipeline/**

Built with Python, PostgreSQL, Docker and GitHub Pages.

## How it works

```
Steam API -> Python -> PostgreSQL -> data.json -> website
```

Each run saves a new snapshot, so the price history grows day after day. If one game fails, the error is logged and the run continues.

## Setup

Requires Docker Desktop and Python 3.13 or later.

```powershell
copy .env.example .env          # then set the password in both lines
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
docker compose up -d --wait     # starts the database and creates the tables
python seed.py                  # adds 5 games
python seed_top.py              # goes up to 500 games
```

## Usage

```powershell
python -m steam_pipeline.run    # collects the data (about 18 min)
python export_site.py           # updates docs/data.json
pytest                          # runs the tests
```

`daily.py` runs the collection, then updates the website. Windows Task Scheduler starts it every day.

To see the website locally, run `python -m http.server -d docs 8000` and open http://localhost:8000.

## Project structure

| Path | Role |
|---|---|
| `steam_pipeline/run.py` | Runs the collection |
| `steam_pipeline/steam_client.py` | Calls the Steam APIs |
| `steam_pipeline/transform.py` | Turns the JSON into clean data |
| `steam_pipeline/db.py` | Contains all the SQL queries |
| `steam_pipeline/config.py` | Reads the settings from `.env` |
| `sql/schema.sql` | Creates the tables |
| `seed.py`, `seed_top.py` | Choose the games to track |
| `export_site.py` | Exports the data for the website |
| `daily.py` | Daily job |
| `docs/` | Website |
| `tests/` | Tests, with saved Steam responses |

## Design choices

- **Separate roles:** API calls, parsing and SQL are in different files, so the parsing is tested without network or database.
- **One commit per game:** an error on one game never loses the others.
- **Dates set by PostgreSQL:** there is only one clock.
