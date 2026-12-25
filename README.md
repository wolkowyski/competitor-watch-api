# CompetitorWatch API

[![Tests](https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml/badge.svg)](https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/Python-3.11%20|%203.14-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Ruff](https://img.shields.io/badge/lint-ruff-D7FF64?logo=ruff&logoColor=black)](https://docs.astral.sh/ruff/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**A REST API that ingests a competitor's product catalog, normalizes prices and stock, and keeps a history of every price and stock change**, so the catalog can be queried and monitored instead of checked by hand.

Built as the capstone of the **FlyRank Backend AI Engineering** track ([v1.0.0](https://github.com/wolkowyski/competitor-watch-api/releases/tag/v1.0.0) is the submitted version) and extended afterwards with price tracking, Docker and a stricter test suite.

![Swagger UI with the ingestion, query and price-tracking endpoints](docs/img/endpoints.png)

## Highlights

- **Price and stock tracking:** each sync records a history row only when something changed, and `GET /catalog/changes` lists what moved across the whole catalog.
- **Polite scraping pipeline:** follows pagination, waits 500 ms between requests, identifies itself with a User-Agent and caches pages on disk with an expiry.
- **Signed, expiring JWTs (HS256)** on the routes that write; credentials compared in constant time.
- **Honest data:** a field that cannot be parsed is stored as `null` or skipped, never invented; a sync that cannot reach the site answers `502` and is logged as `FAILED`.
- **33 offline tests** (pytest, no network), ruff, CI on Python 3.11 and 3.14, pinned dependencies with Dependabot, and a Docker image on GitHub Container Registry.

## Quick start

**With Docker:**

```bash
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
docker compose up --build -d        # API on http://localhost:8000, data in a named volume
```

**With Python 3.11+:**

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                # set JWT_SECRET, API_USERNAME and API_PASSWORD
uvicorn app.main:app --reload --port 8000
```

Interactive documentation: [http://localhost:8000/docs](http://localhost:8000/docs). The demo target is [books.toscrape.com](https://books.toscrape.com), a public sandbox built for scraping practice that stands in for a competitor's store.

## Walkthrough

```bash
# 1. Get a JWT (default demo credentials: admin / change-me)
TOKEN=$(curl -s -X POST localhost:8000/auth/token -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "change-me"}' | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Ingest the catalog: 3 pages, 60 products
curl -s -X POST localhost:8000/catalog/sync -H "Authorization: Bearer $TOKEN"
# {"status":"success","items_ingested":60,"items_skipped":0,"new_products":60,"changed_products":0,"source_pages":3,"duration_ms":4706}

# 3. Query with filters and pagination (the total is in the X-Total-Count header)
curl -i "localhost:8000/catalog/products?min_price=20&max_price=30&limit=5"
curl -s "localhost:8000/catalog/products?search=attic"

# 4. Price history of a product, and every change in the catalog since a date
curl -s localhost:8000/catalog/products/1/history
curl -s "localhost:8000/catalog/changes?since=2026-12-01T00:00:00Z"

# 5. Sync again: pages come from the cache for an hour; ?refresh=true fetches them again
curl -s -X POST "localhost:8000/catalog/sync?refresh=true" -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/catalog/syncs
```

A change looks like this:

```json
{
  "product_id": 1,
  "title": "A Light in the Attic",
  "previous_price_gbp": 51.77,
  "price_gbp": 47.5,
  "previous_availability_text": "In stock",
  "availability_text": "In stock",
  "observed_at": "2026-12-05T09:00:12+00:00"
}
```

> The sandbox site never changes its prices, so against it `/catalog/changes` stays empty. The tests simulate price and stock changes to cover that path.

To explore the query endpoints without touching the network, `python -m app.seed` loads five sample products.

## Endpoints

| Method | Path | Auth | Description |
|---|---|---|---|
| `GET` | `/health` | | Liveness and database check |
| `POST` | `/auth/token` | | Exchange credentials for a JWT |
| `POST` | `/catalog/sync` | JWT | Crawl the catalog, upsert products, record changes. `?refresh=true` skips the cache. `502` if no page could be read |
| `GET` | `/catalog/syncs` | | Recent sync runs, failed ones included |
| `GET` | `/catalog/products` | | List with `min_price`, `max_price`, `search`, `limit`, `offset` |
| `GET` | `/catalog/products/{id}` | | One product |
| `DELETE` | `/catalog/products/{id}` | JWT | Remove a product and its history |
| `GET` | `/catalog/products/{id}/history` | | Every observed price and stock state, oldest first |
| `GET` | `/catalog/changes` | | Price and stock changes, newest first. `?since=` (ISO 8601) and `limit` |

## How it works

```mermaid
flowchart LR
    A[POST /catalog/sync] --> B{Page cached<br/>and fresh?}
    B -- yes --> D[Parse products]
    B -- no --> C[GET page<br/>500 ms delay] --> D
    D --> E{Product known?}
    E -- no --> F[Insert product<br/>+ first history row]
    E -- yes --> G{Price or stock<br/>changed?}
    G -- yes --> H[Update product<br/>+ history row]
    G -- no --> I[Update fetched_at]
    F & H & I --> J[(SQLite)]
```

- **Stable ids:** products are upserted by URL, so a product keeps its id across syncs.
- **Append-only history:** `price_history` gets a row only when a product first appears or its price or stock changes, so repeated syncs do not grow the table. `/catalog/changes` compares each row with the previous one of the same product using the `LAG` window function.
- **One transaction per sync:** all upserts, history rows and the sync log entry are committed together.

| File | Responsibility |
|---|---|
| [`main.py`](app/main.py) | FastAPI app and routes |
| [`scraper.py`](app/scraper.py) | Crawler, disk cache, parsing, upsert and history |
| [`auth.py`](app/auth.py) | JWT issuing and validation |
| [`database.py`](app/database.py) | SQLite connection, schema and the v1.0 upgrade |
| [`models.py`](app/models.py) | Pydantic request and response models |
| [`seed.py`](app/seed.py) | Offline sample data |

## Configuration

Set in `.env` (see [`.env.example`](.env.example)) or as environment variables:

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET` | random per process | Signing key. Without it, tokens die on restart |
| `JWT_EXPIRE_MINUTES` | `30` | Token lifetime |
| `API_USERNAME` / `API_PASSWORD` | `admin` / `change-me` | Credentials for `/auth/token` |
| `DATABASE_FILE` | `competitor_data.db` | SQLite file |
| `CACHE_DIR` | `cache` | Cached HTML pages |
| `CACHE_TTL_SECONDS` | `3600` | How long a cached page is reused |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -v
ruff check . && ruff format --check .
```

The suite never touches the network: catalog pages are served from in-memory HTML and `requests.get` is replaced where needed. It covers the login flow and rejected tokens (missing, malformed, expired, signed with another secret), ingestion across pages, stable ids, price history and changes, the `since` filter, failed syncs, cache expiry and refresh, charset decoding, unparseable prices, pagination, cascading deletes and the upgrade of a v1.0 database.

## Docker image

Every version tag publishes the image to GitHub Container Registry:

```bash
docker run -p 8000:8000 -e JWT_SECRET=change-me-to-something-long -v competitorwatch:/data \
  ghcr.io/wolkowyski/competitor-watch-api:latest
```

## Limitations

- **One source:** the parser targets the markup of books.toscrape.com. Another store needs its own selectors.
- **Synchronous sync:** ingestion runs inside the request (about 4–5 s for 3 pages without cache). Scheduling is left to an external cron or a CI job calling `POST /catalog/sync`.
- **Single user:** one set of credentials from the environment; no user table or roles.
- **SQLite:** fine for one instance; several replicas writing at once would need PostgreSQL.

## The 10x claim (capstone)

Checking 60 competitor products by hand (open each page, copy price and stock into a spreadsheet) takes well over an hour. One authenticated call ingests and indexes them in about 4–5 seconds, 1.5 s of which is the deliberate delay between requests, and in a few dozen milliseconds when the pages are cached. With the price history, the manual comparison against last week's spreadsheet disappears too.

The capstone asked for five concepts: API endpoints, database persistence, authentication, caching, and a fifth one by choice. Background jobs were swapped for the web scraping pipeline, because the value of the project is turning external web data into structured, queryable records.

## License

[MIT](LICENSE) © 2026 Braian Wolkowyski.

Part of [Braian Wolkowyski](https://github.com/wolkowyski)'s portfolio.
