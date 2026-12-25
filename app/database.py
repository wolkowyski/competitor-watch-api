"""SQLite connection and schema."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from app import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    product_url TEXT NOT NULL UNIQUE,
    price_text TEXT NOT NULL,
    price_gbp REAL NOT NULL,
    availability_text TEXT NOT NULL,
    rating_text TEXT,
    source_page TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);

-- One row per observed state: written when a product first appears and every time
-- its price or stock changes, so unchanged re-syncs do not grow the table.
CREATE TABLE IF NOT EXISTS price_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_id INTEGER NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    price_gbp REAL NOT NULL,
    availability_text TEXT NOT NULL,
    observed_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_price_history_product ON price_history (product_id, observed_at);
CREATE INDEX IF NOT EXISTS idx_price_history_observed ON price_history (observed_at);

CREATE TABLE IF NOT EXISTS sync_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL,
    duration_ms INTEGER NOT NULL,
    items_ingested INTEGER NOT NULL,
    status TEXT NOT NULL,
    pages_read INTEGER NOT NULL DEFAULT 0,
    new_products INTEGER NOT NULL DEFAULT 0,
    changed_products INTEGER NOT NULL DEFAULT 0,
    error TEXT
);
"""


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(config.DATABASE_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def connect() -> Iterator[sqlite3.Connection]:
    """Connection that commits on success, rolls back on error and always closes."""
    conn = get_db()
    try:
        with conn:
            yield conn
    finally:
        conn.close()


SYNC_LOG_COLUMNS_ADDED_IN_1_1 = {
    "pages_read": "INTEGER NOT NULL DEFAULT 0",
    "new_products": "INTEGER NOT NULL DEFAULT 0",
    "changed_products": "INTEGER NOT NULL DEFAULT 0",
    "error": "TEXT",
}


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # Databases created by v1.0 already have sync_logs without the new columns
        existing = {row["name"] for row in conn.execute("PRAGMA table_info(sync_logs)")}
        for column, definition in SYNC_LOG_COLUMNS_ADDED_IN_1_1.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE sync_logs ADD COLUMN {column} {definition}")
        # v1.0 had no history: without a starting point, the first price change after the upgrade would be lost
        conn.execute(
            """INSERT INTO price_history (product_id, price_gbp, availability_text, observed_at)
               SELECT id, price_gbp, availability_text, fetched_at FROM products
               WHERE id NOT IN (SELECT product_id FROM price_history)"""
        )
