import os
import sqlite3
import sys
import time

import pytest
from conftest import PAGE_1, make_page


class FakeResponse:
    def __init__(self, text, status_code=200, headers=None):
        self.text = text
        self.status_code = status_code
        self.headers = headers or {"Content-Type": "text/html; charset=utf-8"}


@pytest.fixture()
def fake_get(app_env, monkeypatch):
    """Replaces requests.get and counts the outbound calls."""
    calls = []

    def get(url, headers, timeout):
        calls.append(url)
        return FakeResponse(f"<html>fetch #{len(calls)}</html>")

    monkeypatch.setattr(app_env.scraper.requests, "get", get)
    monkeypatch.setattr(app_env.scraper, "REQUEST_DELAY", 0)
    return calls


def test_fresh_cache_is_reused(app_env, fake_get):
    fetch = app_env.real_fetch
    first = fetch("https://example.test/p1", "p1")
    assert fetch("https://example.test/p1", "p1") == first
    assert len(fake_get) == 1


def test_stale_cache_is_fetched_again(app_env, fake_get):
    fetch = app_env.real_fetch
    fetch("https://example.test/p1", "p1")
    cache_file = os.path.join(app_env.scraper.CACHE_DIR, "p1.html")
    old = time.time() - app_env.scraper.CACHE_TTL_SECONDS - 1
    os.utime(cache_file, (old, old))

    assert fetch("https://example.test/p1", "p1") == "<html>fetch #2</html>"
    assert len(fake_get) == 2


def test_refresh_ignores_the_cache(app_env, fake_get):
    fetch = app_env.real_fetch
    fetch("https://example.test/p1", "p1")
    assert fetch("https://example.test/p1", "p1", refresh=True) == "<html>fetch #2</html>"


def test_http_errors_are_not_cached(app_env, monkeypatch):
    monkeypatch.setattr(app_env.scraper, "REQUEST_DELAY", 0)
    monkeypatch.setattr(app_env.scraper.requests, "get", lambda *a, **k: FakeResponse("down", 503))
    assert app_env.real_fetch("https://example.test/p1", "p1") is None
    assert not os.path.exists(os.path.join(app_env.scraper.CACHE_DIR, "p1.html"))


def test_page_without_declared_charset_is_decoded_as_utf8(app_env, monkeypatch):
    """books.toscrape.com sends no charset; requests would decode "£" as "Â£"."""
    import requests

    raw = "<p class='price_color'>£51.77</p>".encode()
    resp = requests.Response()
    resp.status_code = 200
    resp._content = raw
    resp.headers["Content-Type"] = "text/html"
    resp.encoding = "ISO-8859-1"  # what requests infers from a bare text/html
    monkeypatch.setattr(app_env.scraper, "REQUEST_DELAY", 0)
    monkeypatch.setattr(app_env.scraper.requests, "get", lambda *a, **k: resp)

    assert app_env.real_fetch("https://example.test/p1", "p1") == "<p class='price_color'>£51.77</p>"


def test_missing_rating_is_null_not_invented(app_env):
    html = make_page([dict(PAGE_1[0], rating="")], False)
    products, skipped, _ = app_env.scraper.parse_page(html, "https://example.test/page-1.html")
    assert skipped == 0
    assert products[0]["rating_text"] is None


def test_unparseable_price_is_skipped_not_zero(app_env):
    html = make_page([dict(PAGE_1[0], price="N/A"), PAGE_1[1]], False)
    products, skipped, _ = app_env.scraper.parse_page(html, "https://example.test/page-1.html")
    assert [p["title"] for p in products] == ["Middle Book"]
    assert skipped == 1


@pytest.mark.parametrize(("text", "expected"), [("£51.77", 51.77), ("£1,299.00", 1299.0), ("£12", 12.0), ("N/A", None)])
def test_parse_price(app_env, text, expected):
    assert app_env.scraper.parse_price(text) == expected


def test_v1_0_database_is_upgraded(app_env, tmp_path, monkeypatch):
    """A sync_logs table created by v1.0 gets the new columns on startup."""
    old_db = tmp_path / "old.db"
    with sqlite3.connect(old_db) as conn:
        conn.execute(
            "CREATE TABLE sync_logs (id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, duration_ms INTEGER NOT NULL,"
            " items_ingested INTEGER NOT NULL, status TEXT NOT NULL)"
        )
    database = sys.modules["database"]
    monkeypatch.setattr(database, "DB_PATH", str(old_db))
    database.init_db()

    with sqlite3.connect(old_db) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sync_logs)")}
    assert {"pages_read", "new_products", "changed_products", "error"} <= columns
