import os
import sqlite3
import time

import pytest
import requests
from conftest import PAGE_1, make_page

from app import config, scraper
from app.database import init_db
from app.scraper import fetch_html_cached as fetch


class FakeResponse:
    def __init__(self, text, status_code=200, headers=None):
        self.text = text
        self.status_code = status_code
        self.headers = headers or {"Content-Type": "text/html; charset=utf-8"}


@pytest.fixture()
def fake_get(monkeypatch):
    """Replaces requests.get and counts the outbound calls."""
    calls = []

    def get(url, headers, timeout):
        calls.append(url)
        return FakeResponse(f"<html>fetch #{len(calls)}</html>")

    monkeypatch.setattr(scraper.requests, "get", get)
    return calls


def test_fresh_cache_is_reused(fake_get):
    first = fetch("https://example.test/p1", "p1")
    assert fetch("https://example.test/p1", "p1") == first
    assert len(fake_get) == 1


def test_stale_cache_is_fetched_again(fake_get):
    fetch("https://example.test/p1", "p1")
    cache_file = os.path.join(config.CACHE_DIR, "p1.html")
    old = time.time() - config.CACHE_TTL_SECONDS - 1
    os.utime(cache_file, (old, old))

    assert fetch("https://example.test/p1", "p1") == "<html>fetch #2</html>"
    assert len(fake_get) == 2


def test_refresh_ignores_the_cache(fake_get):
    fetch("https://example.test/p1", "p1")
    assert fetch("https://example.test/p1", "p1", refresh=True) == "<html>fetch #2</html>"


def test_http_errors_are_not_cached(monkeypatch):
    monkeypatch.setattr(scraper.requests, "get", lambda *a, **k: FakeResponse("down", 503))
    assert fetch("https://example.test/p1", "p1") is None
    assert not os.path.exists(os.path.join(config.CACHE_DIR, "p1.html"))


def test_page_without_declared_charset_is_decoded_as_utf8(monkeypatch):
    """books.toscrape.com sends no charset; requests would decode "£" as "Â£"."""
    raw = "<p class='price_color'>£51.77</p>".encode()
    resp = requests.Response()
    resp.status_code = 200
    resp._content = raw
    resp.headers["Content-Type"] = "text/html"
    resp.encoding = "ISO-8859-1"  # what requests infers from a bare text/html
    monkeypatch.setattr(scraper.requests, "get", lambda *a, **k: resp)

    assert fetch("https://example.test/p1", "p1") == "<p class='price_color'>£51.77</p>"


def test_missing_rating_is_null_not_invented():
    html = make_page([dict(PAGE_1[0], rating="")], False)
    products, skipped, _ = scraper.parse_page(html, "https://example.test/page-1.html")
    assert skipped == 0
    assert products[0]["rating_text"] is None


def test_unparseable_price_is_skipped_not_zero():
    html = make_page([dict(PAGE_1[0], price="N/A"), PAGE_1[1]], False)
    products, skipped, _ = scraper.parse_page(html, "https://example.test/page-1.html")
    assert [p["title"] for p in products] == ["Middle Book"]
    assert skipped == 1


@pytest.mark.parametrize(("text", "expected"), [("£51.77", 51.77), ("£1,299.00", 1299.0), ("£12", 12.0), ("N/A", None)])
def test_parse_price(text, expected):
    assert scraper.parse_price(text) == expected


def test_v1_0_database_is_upgraded(tmp_path, monkeypatch):
    """A sync_logs table created by v1.0 gets the new columns on startup."""
    old_db = tmp_path / "old.db"
    with sqlite3.connect(old_db) as conn:
        conn.execute(
            "CREATE TABLE sync_logs (id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, duration_ms INTEGER NOT NULL,"
            " items_ingested INTEGER NOT NULL, status TEXT NOT NULL)"
        )
    monkeypatch.setattr(config, "DATABASE_FILE", str(old_db))
    init_db()

    with sqlite3.connect(old_db) as conn:
        columns = {row[1] for row in conn.execute("PRAGMA table_info(sync_logs)")}
    assert {"pages_read", "new_products", "changed_products", "error"} <= columns
