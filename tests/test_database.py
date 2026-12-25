import sqlite3

import pytest

from app import config
from app.catalog import price_changes, store_products
from app.database import connect, init_db

V1_0_SCHEMA = """
CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, product_url TEXT NOT NULL UNIQUE,
    price_text TEXT NOT NULL, price_gbp REAL NOT NULL, availability_text TEXT NOT NULL, rating_text TEXT,
    description TEXT, source_page TEXT NOT NULL, fetched_at TEXT NOT NULL
);
CREATE TABLE sync_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp TEXT NOT NULL, duration_ms INTEGER NOT NULL,
    items_ingested INTEGER NOT NULL, status TEXT NOT NULL
);
INSERT INTO products (title, product_url, price_text, price_gbp, availability_text, source_page, fetched_at)
VALUES ('Old Book', 'https://example.test/old', '£20.00', 20.0, 'In stock', 'page-1', '2026-10-01T00:00:00+00:00');
"""


@pytest.fixture()
def v1_0_database():
    conn = sqlite3.connect(config.DATABASE_FILE)
    conn.executescript(V1_0_SCHEMA)
    conn.close()


def test_v1_0_sync_logs_get_the_new_columns(v1_0_database):
    init_db()
    with connect() as conn:
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(sync_logs)")}
    assert {"pages_read", "new_products", "changed_products", "error"} <= columns


def test_first_change_after_the_v1_0_upgrade_is_tracked(v1_0_database):
    init_db()
    init_db()  # restarting must not duplicate the starting point
    product = {
        "title": "Old Book",
        "product_url": "https://example.test/old",
        "price_text": "£15.00",
        "price_gbp": 15.0,
        "availability_text": "In stock",
        "rating_text": None,
        "source_page": "page-1",
    }
    with connect() as conn:
        assert store_products(conn, [product], "2026-12-01T00:00:00+00:00") == (0, 1)
        changes = price_changes(conn, None, 10)
    assert [(c["previous_price_gbp"], c["price_gbp"]) for c in changes] == [(20.0, 15.0)]
