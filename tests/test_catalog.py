import time
from concurrent.futures import ThreadPoolExecutor

from conftest import PAGE_1, make_page

from app import scraper
from app.database import connect


def sync(client, headers, **params):
    return client.post("/catalog/sync", headers=headers, params=params)


def product_by_title(client, title):
    return next(p for p in client.get("/catalog/products").json() if p["title"] == title)


def test_sync_ingests_every_page(client, headers):
    r = sync(client, headers)
    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "success"
    assert body["items_ingested"] == 3
    assert body["new_products"] == 3
    assert body["changed_products"] == 0
    assert body["source_pages"] == 2  # pages actually read, not the requested maximum
    assert len(client.get("/catalog/products").json()) == 3


def test_resync_keeps_ids_and_updates_prices(pages, client, headers):
    sync(client, headers)
    before = {p["product_url"]: p["id"] for p in client.get("/catalog/products").json()}

    pages["page_1"] = make_page([dict(PAGE_1[0], price="9.99"), PAGE_1[1]], True)
    body = sync(client, headers).json()

    assert body["new_products"] == 0
    assert body["changed_products"] == 1
    after = client.get("/catalog/products").json()
    assert {p["product_url"]: p["id"] for p in after} == before
    assert product_by_title(client, "Cheap Book")["price_gbp"] == 9.99


def test_price_history_records_only_changes(pages, client, headers):
    sync(client, headers)
    sync(client, headers)  # nothing changed: no new history rows
    cheap_id = product_by_title(client, "Cheap Book")["id"]
    assert len(client.get(f"/catalog/products/{cheap_id}/history").json()) == 1

    pages["page_1"] = make_page([dict(PAGE_1[0], price="9.99"), PAGE_1[1]], True)
    sync(client, headers)

    history = client.get(f"/catalog/products/{cheap_id}/history").json()
    assert [h["price_gbp"] for h in history] == [12.5, 9.99]


def test_changes_lists_price_and_stock_changes(pages, client, headers):
    sync(client, headers)
    pages["page_1"] = make_page(
        [dict(PAGE_1[0], price="9.99"), dict(PAGE_1[1], stock="Out of stock")],
        True,
    )
    sync(client, headers)

    changes = {c["title"]: c for c in client.get("/catalog/changes").json()}
    assert set(changes) == {"Cheap Book", "Middle Book"}  # first sightings are not changes
    assert changes["Cheap Book"]["previous_price_gbp"] == 12.5
    assert changes["Cheap Book"]["price_gbp"] == 9.99
    assert changes["Middle Book"]["previous_availability_text"] == "In stock"
    assert changes["Middle Book"]["availability_text"] == "Out of stock"


def test_changes_since_filters_older_changes(pages, client, headers):
    sync(client, headers)
    pages["page_1"] = make_page([dict(PAGE_1[0], price="9.99"), PAGE_1[1]], True)
    sync(client, headers)

    assert len(client.get("/catalog/changes", params={"since": "2000-01-01T00:00:00Z"}).json()) == 1
    assert client.get("/catalog/changes", params={"since": "2999-01-01T00:00:00Z"}).json() == []


def test_history_of_unknown_product_is_404(client):
    assert client.get("/catalog/products/999/history").status_code == 404


def test_simultaneous_syncs_run_one_after_another(client, headers, monkeypatch):
    active, overlapped = [], []

    def slow_fetch(url, key, refresh=False):
        overlapped.extend(active)
        active.append(key)
        time.sleep(0.05)
        active.pop()
        return make_page(PAGE_1, False)

    monkeypatch.setattr(scraper, "fetch_html_cached", slow_fetch)
    with ThreadPoolExecutor(4) as pool:
        codes = [r.status_code for r in pool.map(lambda _: sync(client, headers), range(4))]
    assert codes == [201] * 4
    assert not overlapped


def test_failed_sync_returns_502_and_is_logged(pages, client, headers):
    pages.clear()  # every fetch fails
    r = sync(client, headers)
    assert r.status_code == 502
    assert client.get("/catalog/products").json() == []

    last = client.get("/catalog/syncs").json()[0]
    assert last["status"] == "FAILED"
    assert last["error"]


def test_sync_that_loses_a_page_is_partial(pages, client, headers):
    del pages["page_2"]
    body = sync(client, headers).json()
    assert body["status"] == "partial"
    assert body["items_ingested"] == 2  # page 1 is kept

    last = client.get("/catalog/syncs").json()[0]
    assert last["status"] == "PARTIAL"
    assert last["error"] == "Page 2 could not be fetched"


def test_sync_log_lists_completed_runs(client, headers):
    sync(client, headers)
    last = client.get("/catalog/syncs").json()[0]
    assert last["status"] == "COMPLETED"
    assert last["items_ingested"] == 3
    assert last["pages_read"] == 2


def test_filters(client, headers):
    sync(client, headers)
    cheap = client.get("/catalog/products", params={"max_price": 20}).json()
    assert [p["title"] for p in cheap] == ["Cheap Book"]
    pricey = client.get("/catalog/products", params={"min_price": 30}).json()
    assert [p["title"] for p in pricey] == ["Pricey Book"]
    found = client.get("/catalog/products", params={"search": "pricey"}).json()
    assert [p["title"] for p in found] == ["Pricey Book"]
    assert client.get("/catalog/products", params={"search": "%"}).json() == []


def test_pagination_and_total_count(client, headers):
    sync(client, headers)
    r = client.get("/catalog/products", params={"limit": 1, "offset": 1})
    assert r.headers["x-total-count"] == "3"
    assert [p["title"] for p in r.json()] == ["Middle Book"]
    assert client.get("/catalog/products", params={"limit": 0}).status_code == 422


def test_get_and_delete_product(client, headers):
    sync(client, headers)
    product_id = client.get("/catalog/products").json()[0]["id"]

    assert client.get(f"/catalog/products/{product_id}").status_code == 200
    assert client.delete(f"/catalog/products/{product_id}").status_code == 401
    assert client.delete(f"/catalog/products/{product_id}", headers=headers).status_code == 204
    assert client.get(f"/catalog/products/{product_id}").status_code == 404
    assert client.get(f"/catalog/products/{product_id}/history").status_code == 404
    assert client.delete(f"/catalog/products/{product_id}", headers=headers).status_code == 404


def test_delete_also_removes_history(client, headers):
    sync(client, headers)
    product_id = client.get("/catalog/products").json()[0]["id"]
    client.delete(f"/catalog/products/{product_id}", headers=headers)

    with connect() as conn:
        left = conn.execute("SELECT count(*) FROM price_history WHERE product_id = ?", (product_id,)).fetchone()[0]
    assert left == 0


def test_numbers_beyond_sqlite_range_are_rejected(client):
    assert client.get(f"/catalog/products/{2**63}").status_code == 422
    assert client.get("/catalog/products", params={"offset": 2**63}).status_code == 422
