"""API tests. The scraper never touches the network: pages come from fixtures."""
import importlib
import sys
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PAGE_TEMPLATE = """
<html><body>
{pods}
{next}
</body></html>
"""
POD_TEMPLATE = """
<article class="product_pod">
  <p class="star-rating {rating}"></p>
  <h3><a href="{slug}/index.html" title="{title}">{title}</a></h3>
  <p class="price_color">£{price}</p>
  <p class="instock availability">In stock</p>
</article>
"""


def make_page(books, has_next):
    pods = "".join(POD_TEMPLATE.format(**b) for b in books)
    nxt = '<li class="next"><a href="page-2.html">next</a></li>' if has_next else ""
    return PAGE_TEMPLATE.format(pods=pods, next=nxt)


PAGE_1 = [
    {"slug": "cheap-book_1", "title": "Cheap Book", "price": "12.50", "rating": "Two"},
    {"slug": "mid-book_2", "title": "Middle Book", "price": "25.00", "rating": "Four"},
]
PAGE_2 = [
    {"slug": "pricey-book_3", "title": "Pricey Book", "price": "51.77", "rating": "Five"},
]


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
    monkeypatch.setattr(scraper, "fetch_html_cached", lambda url, key: pages.get(key))
    return main, scraper, pages


@pytest.fixture()
def client(app_env):
    return TestClient(app_env[0].app)


def login(client, username="tester", password="s3cret"):
    return client.post("/auth/token", json={"username": username, "password": password})


def auth_header(client):
    token = login(client).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "healthy", "database": "connected"}


def test_login_returns_signed_jwt(client):
    r = login(client)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    claims = jwt.decode(body["access_token"], "test-secret-that-is-long-enough-for-hs256",
                        algorithms=["HS256"], issuer="competitor-watch-api")
    assert claims["sub"] == "tester"
    assert claims["exp"] > claims["iat"]


def test_login_with_wrong_password_is_rejected(client):
    assert login(client, password="wrong").status_code == 401


def test_sync_requires_token(client):
    r = client.post("/catalog/sync")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("token", [
    "secret_anything",             # used to be accepted by a prefix check
    "secret_demo_jwt_token_2026",  # the old hard-coded token
    "not-a-jwt",
])
def test_invalid_tokens_are_rejected(client, token):
    r = client.post("/catalog/sync", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_token_signed_with_another_secret_is_rejected(client):
    forged = jwt.encode({"sub": "tester", "iss": "competitor-watch-api", "iat": 0, "exp": 4102444800},
                        "another-secret-of-similar-length-1234", algorithm="HS256")
    r = client.post("/catalog/sync", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_expired_token_is_rejected(app_env, client):
    main = app_env[0]
    expired = main.create_access_token("tester", expires_minutes=-1)
    r = client.post("/catalog/sync", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401
    assert r.json()["detail"]["error"] == "Token expired"


def test_sync_ingests_every_page(client):
    r = client.post("/catalog/sync", headers=auth_header(client))
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "success"
    assert body["items_ingested"] == 3
    assert body["source_pages"] == 2  # pages actually read, not the requested maximum
    assert len(client.get("/catalog/products").json()) == 3


def test_resync_keeps_ids_and_updates_prices(app_env, client):
    _, _, pages = app_env
    headers = auth_header(client)
    client.post("/catalog/sync", headers=headers)
    before = {p["product_url"]: p["id"] for p in client.get("/catalog/products").json()}

    changed = [dict(PAGE_1[0], price="9.99"), PAGE_1[1]]
    pages["page_1"] = make_page(changed, True)
    client.post("/catalog/sync", headers=headers)

    after = client.get("/catalog/products").json()
    assert {p["product_url"]: p["id"] for p in after} == before
    cheap = next(p for p in after if p["title"] == "Cheap Book")
    assert cheap["price_gbp"] == 9.99


def test_filters(client):
    client.post("/catalog/sync", headers=auth_header(client))
    cheap = client.get("/catalog/products", params={"max_price": 20}).json()
    assert [p["title"] for p in cheap] == ["Cheap Book"]
    found = client.get("/catalog/products", params={"search": "pricey"}).json()
    assert [p["title"] for p in found] == ["Pricey Book"]


def test_get_and_delete_product(client):
    headers = auth_header(client)
    client.post("/catalog/sync", headers=headers)
    product_id = client.get("/catalog/products").json()[0]["id"]

    assert client.get(f"/catalog/products/{product_id}").status_code == 200
    assert client.delete(f"/catalog/products/{product_id}").status_code == 401
    assert client.delete(f"/catalog/products/{product_id}", headers=headers).status_code == 204
    assert client.get(f"/catalog/products/{product_id}").status_code == 404
    assert client.delete(f"/catalog/products/{product_id}", headers=headers).status_code == 404
