"""Shared fixtures. The scraper never touches the network: pages come from in-memory HTML."""

import pytest
from fastapi.testclient import TestClient

from app import config, scraper
from app.main import app

JWT_SECRET = "test-secret-that-is-long-enough-for-hs256"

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


@pytest.fixture(autouse=True)
def settings(tmp_path, monkeypatch):
    """Every test gets its own database, cache and credentials, and no polite delay."""
    monkeypatch.setattr(config, "JWT_SECRET", JWT_SECRET)
    monkeypatch.setattr(config, "API_USERNAME", "tester")
    monkeypatch.setattr(config, "API_PASSWORD", "s3cret")
    monkeypatch.setattr(config, "DATABASE_FILE", str(tmp_path / "test.db"))
    monkeypatch.setattr(config, "CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(scraper, "REQUEST_DELAY", 0)


@pytest.fixture()
def pages(monkeypatch):
    """The catalog the crawler sees. Change an entry to simulate the site changing, or delete it to make it fail."""
    catalog = {"page_1": make_page(PAGE_1, True), "page_2": make_page(PAGE_2, False)}
    monkeypatch.setattr(scraper, "fetch_html_cached", lambda url, key, refresh=False: catalog.get(key))
    return catalog


@pytest.fixture()
def client(pages):
    with TestClient(app) as test_client:  # the context manager runs the startup hook
        yield test_client


def login(client, username="tester", password="s3cret"):
    return client.post("/auth/token", json={"username": username, "password": password})


@pytest.fixture()
def headers(client):
    token = login(client).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
