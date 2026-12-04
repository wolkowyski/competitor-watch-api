"""Shared fixtures. The scraper never touches the network: pages come from in-memory HTML."""

import importlib
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PAGE_TEMPLATE = "<html><body>{pods}{next}</body></html>"
POD_TEMPLATE = """
<article class="product_pod">
  <p class="star-rating {rating}"></p>
  <h3><a href="{slug}/index.html" title="{title}">{title}</a></h3>
  <p class="price_color">£{price}</p>
  <p class="instock availability">{stock}</p>
</article>
"""

PAGE_1 = [
    {"slug": "cheap-book_1", "title": "Cheap Book", "price": "12.50", "rating": "Two", "stock": "In stock"},
    {"slug": "mid-book_2", "title": "Middle Book", "price": "25.00", "rating": "Four", "stock": "In stock"},
]
PAGE_2 = [
    {"slug": "pricey-book_3", "title": "Pricey Book", "price": "51.77", "rating": "Five", "stock": "In stock"},
]


def make_page(books, has_next):
    pods = "".join(POD_TEMPLATE.format(**b) for b in books)
    nxt = '<li class="next"><a href="page-2.html">next</a></li>' if has_next else ""
    return PAGE_TEMPLATE.format(pods=pods, next=nxt)


@pytest.fixture()
def app_env(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "test-secret-that-is-long-enough-for-hs256")
    monkeypatch.setenv("API_USERNAME", "tester")
    monkeypatch.setenv("API_PASSWORD", "s3cret")
    monkeypatch.setenv("DATABASE_FILE", str(tmp_path / "test.db"))
    monkeypatch.setenv("CACHE_DIR", str(tmp_path / "cache"))
    # Reload so every module reads the test configuration
    for name in ("auth", "database", "scraper", "main"):
        sys.modules.pop(name, None)
    main = importlib.import_module("main")
    scraper = importlib.import_module("scraper")

    pages = {"page_1": make_page(PAGE_1, True), "page_2": make_page(PAGE_2, False)}
    real_fetch = scraper.fetch_html_cached
    monkeypatch.setattr(scraper, "fetch_html_cached", lambda url, key, refresh=False: pages.get(key))
    return SimpleNamespace(main=main, scraper=scraper, pages=pages, real_fetch=real_fetch, tmp_path=tmp_path)


@pytest.fixture()
def client(app_env):
    return TestClient(app_env.main.app)


def login(client, username="tester", password="s3cret"):
    return client.post("/auth/token", json={"username": username, "password": password})


@pytest.fixture()
def headers(client):
    token = login(client).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
