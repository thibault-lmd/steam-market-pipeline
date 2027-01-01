"""All the SQL queries of the project."""

import psycopg

from .config import DATABASE_URL


def load_tracked_apps(conn: psycopg.Connection, limit: int | None = None) -> list[int]:
    """Return the active appids, always in the same order."""
    query = "SELECT appid FROM tracked_apps WHERE is_active ORDER BY appid"
    params: tuple = ()
    if limit is not None:
        query += " LIMIT %s"
        params = (limit,)
    rows = conn.execute(query, params).fetchall()
    return [row[0] for row in rows]

def upsert_game(conn: psycopg.Connection, game: dict) -> None:
    """Insert a game, or update it if it already exists."""
    conn.execute(
        """
        INSERT INTO games (appid, name, release_date, developer, publisher, is_free)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (appid) DO UPDATE SET
            name            = EXCLUDED.name,
            release_date    = EXCLUDED.release_date,
            developer       = EXCLUDED.developer,
            publisher       = EXCLUDED.publisher,
            is_free         = EXCLUDED.is_free,
            last_updated_at = now()
        """,
        (
            game["appid"],
            game["name"],
            game["release_date"],
            ", ".join(game["developers"]) or None,
            ", ".join(game["publishers"]) or None,
            game["is_free"],
        ),
    )

def upsert_price(conn: psycopg.Connection, run_id: int, price: dict, is_free: bool) -> None:
    """Save a game's price for one run."""
    conn.execute(
        """
        INSERT INTO price_history (appid, run_id, is_free, initial_price, final_price, discount_percent, currency)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (appid, run_id) DO UPDATE SET
            is_free          = EXCLUDED.is_free,
            initial_price    = EXCLUDED.initial_price,
            final_price      = EXCLUDED.final_price,
            discount_percent = EXCLUDED.discount_percent,
            currency         = EXCLUDED.currency,
            recorded_at      = now()
        """,
        (
            price["appid"],
            run_id,
            is_free,
            price["initial_price"],
            price["final_price"],
            price["discount_percent"],
            price["currency"],
        ),
    )

def seed_game(conn: psycopg.Connection, appid: int, name: str) -> None:
    """Insert a game with a placeholder name."""
    conn.execute(
        """
        INSERT INTO games (appid, name)
        VALUES (%s, %s)
        ON CONFLICT (appid) DO NOTHING
        """,
        (appid, name),
    )

def add_tracked_app(conn: psycopg.Connection, appid: int, source: str) -> None:
    """Track an app. Never reactivates a disabled one."""
    conn.execute(
        """
        INSERT INTO tracked_apps (appid, source)
        VALUES (%s, %s)
        ON CONFLICT (appid) DO UPDATE SET
            source = EXCLUDED.source
        """,
        (appid, source),
    )

def upsert_player_count(conn: psycopg.Connection, run_id: int, appid: int, player_count: int) -> None:
    """Save a game's player count for one run."""
    conn.execute(
        """
        INSERT INTO player_count_history (appid, run_id, player_count)
        VALUES (%s, %s, %s)
        ON CONFLICT (appid, run_id) DO UPDATE SET
            player_count = EXCLUDED.player_count,
            recorded_at  = now()
        """,
        (appid, run_id, player_count),
    )

def load_player_counts(conn: psycopg.Connection) -> dict[int, int]:
    """Return the last known player count of each game."""
    rows = conn.execute(
        """
        SELECT DISTINCT ON (appid) appid, player_count
          FROM player_count_history
         ORDER BY appid, recorded_at DESC
        """
    ).fetchall()
    return dict(rows)

def load_daily_prices(conn: psycopg.Connection) -> list[tuple]:
    """Return the last known price of each paid game for each day."""
    return conn.execute(
        """
        SELECT DISTINCT ON (g.appid, day)
               g.appid, g.name, (p.recorded_at AT TIME ZONE 'Europe/Paris')::date AS day,
               p.final_price, p.initial_price, p.discount_percent, p.currency
          FROM price_history p
          JOIN games g USING (appid)
         WHERE p.final_price IS NOT NULL
         ORDER BY g.appid, day, p.recorded_at DESC
        """
    ).fetchall()

def log_error(
    conn: psycopg.Connection,
    run_id: int,
    appid: int,
    endpoint: str,
    http_status: int | None,
    message: str,
) -> None:
    """Save an error that happened on one game."""
    conn.execute(
        """
        INSERT INTO ingestion_errors (run_id, appid, endpoint, http_status, message)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (run_id, appid, endpoint, http_status, message),
    )

def connect() -> psycopg.Connection:
    """Open a database connection."""
    return psycopg.connect(DATABASE_URL)


def open_run(conn: psycopg.Connection) -> int:
    """Create a run and return its id."""
    row = conn.execute("INSERT INTO ingestion_runs DEFAULT VALUES RETURNING run_id").fetchone()
    conn.commit()
    return row[0]


def close_run(
    conn: psycopg.Connection,
    run_id: int,
    status: str,
    games_processed: int,
    error_message: str | None = None,
) -> None:
    """Mark a run as 'success' or 'failed'. After an error, rollback first."""
    conn.execute(
        """
        UPDATE ingestion_runs
           SET status          = %s,
               finished_at     = now(),
               games_processed = %s,
               error_message   = %s
         WHERE run_id = %s
        """,
        (status, games_processed, error_message, run_id),
    )
    conn.commit()
