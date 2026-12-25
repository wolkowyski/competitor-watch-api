<p align="center"><img src="docs/img/logo.svg" width="88" alt="CompetitorWatch logo: a price line stepping down"></p>

<h1 align="center">CompetitorWatch API</h1>

<p align="center">A REST API that reads a competitor's product catalog and keeps the history of every price and stock change.</p>

<p align="center">
  <a href="https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml"><img src="https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/wolkowyski/competitor-watch-api/releases/latest"><img src="https://img.shields.io/github/v/release/wolkowyski/competitor-watch-api?color=49cc90" alt="Latest release"></a>
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11 or newer">
  <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="MIT license"></a>
</p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a></p>

![Swagger UI: a sync finds two changed prices, and /catalog/changes lists the previous and the new price of each one](docs/img/demo.webp)

<p align="center"><sub>Recorded on the real API. It reads a local copy of the demo store with two prices edited, because the public one never changes them.</sub></p>

## What it is for

Checking a competitor's prices by hand means opening each product and copying numbers into a spreadsheet, and last week's prices are gone unless somebody saved them. This API reads the catalog in one call, stores it in SQLite and records what moved, so "what changed since Monday?" becomes a query.

I built it as the capstone of the FlyRank Backend AI Engineering track ([v1.0.0](https://github.com/wolkowyski/competitor-watch-api/releases/tag/v1.0.0) is the version I submitted) and kept improving it. The demo target is [books.toscrape.com](https://books.toscrape.com), a public sandbox made for scraping practice.

- **Price and stock history.** A sync adds a history row only when something changed.
- **A polite crawler.** It follows the pagination, waits 500 ms between requests, identifies itself, caches pages on disk and never runs two crawls at once.
- **No made-up data.** A product whose price cannot be read is skipped and counted, and a missing rating is `null`. A sync that loses a page says `partial`, and one that reads nothing answers `502`.
- **Signed tokens.** Routes that write need a JWT (HS256) that expires.

## Architecture

```mermaid
flowchart LR
    client([Client])
    subgraph app
        main["main.py<br/>routes and validation"]
        auth["auth.py<br/>JWT"]
        scraper["scraper.py<br/>crawl and parse"]
        catalog["catalog.py<br/>queries"]
        database["database.py<br/>connection and schema"]
    end
    site[["books.toscrape.com"]]
    cache[("Page cache<br/>on disk")]
    db[("SQLite")]

    client -->|HTTP| main
    main -->|write routes| auth
    main -->|sync| scraper
    main -->|read, delete| catalog
    scraper -->|500 ms apart| site
    scraper <--> cache
    scraper -->|store| catalog
    main & scraper -.->|open a connection| database
    catalog & database --> db
```

| Module | Responsibility |
|---|---|
| [`app/main.py`](app/main.py) | Routes, parameter validation and status codes |
| [`app/auth.py`](app/auth.py) | Issues and verifies tokens |
| [`app/scraper.py`](app/scraper.py) | Fetches pages, applies the cache, parses products and runs the sync |
| [`app/catalog.py`](app/catalog.py) | Every query on products, history and sync runs |
| [`app/database.py`](app/database.py) | Connection, schema and the upgrade from v1.0 |
| [`app/models.py`](app/models.py) | Request and response models |
| [`app/config.py`](app/config.py) | Settings from the environment |
| [`app/seed.py`](app/seed.py) | Five sample products, no network needed |

There is one source and one database, so the modules are plain functions that call each other. Interfaces for swapping either one would have a single implementation today.

### What a sync does

```mermaid
flowchart TD
    A["POST /catalog/sync"] --> B{"Page cached<br/>and fresh?"}
    B -- yes --> D["Parse the products"]
    B -- no --> C["Fetch the page"]
    C -- fails --> E{"Any page<br/>read before?"}
    E -- no --> X["502, logged as FAILED"]
    E -- yes --> P["Keep what was read,<br/>logged as PARTIAL"]
    C -- ok --> D
    D -- "next page, up to 3" --> B
    D -- "last page" --> F{"Each product:<br/>already known?"}
    P --> F
    F -- no --> G["Insert it with its<br/>first history row"]
    F -- yes --> H{"Price or stock<br/>changed?"}
    H -- yes --> I["Update it and<br/>add a history row"]
    H -- no --> J["Update fetched_at"]
```

Products, history rows and the log entry are saved in one transaction. Products are matched by URL, so an id stays the same across syncs.

### Data model

```mermaid
erDiagram
    products ||--o{ price_history : "has"
    products {
        integer id PK
        text title
        text product_url UK
        text price_text "as published"
        real price_gbp "parsed"
        text availability_text
        text rating_text "nullable"
        text source_page
        text fetched_at
    }
    price_history {
        integer id PK
        integer product_id FK "deleted with the product"
        real price_gbp
        text availability_text
        text observed_at
    }
    sync_logs {
        integer id PK
        text timestamp
        text status "COMPLETED, PARTIAL or FAILED"
        integer pages_read
        integer items_ingested
        integer new_products
        integer changed_products
        integer duration_ms
        text error "nullable"
    }
```

`GET /catalog/changes` compares each history row with the previous one of the same product using the `LAG` window function, so no column has to store the old price.

## Quick start

With Docker:

```bash
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
docker compose up --build -d
```

With Python 3.11 or newer:

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload
```

The interactive documentation is at [localhost:8000/docs](http://localhost:8000/docs). To try the queries without touching the network, load five sample products with `python -m app.seed`.

There is also a published image:

```bash
docker run -p 8000:8000 -e API_PASSWORD=pick-one -v competitorwatch:/data \
  ghcr.io/wolkowyski/competitor-watch-api:latest
```

## Walkthrough

```bash
# 1. Get a token (these are the demo credentials)
TOKEN=$(curl -s -X POST localhost:8000/auth/token -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "change-me"}' | python -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Read the catalog: 3 pages, 60 products
curl -s -X POST localhost:8000/catalog/sync -H "Authorization: Bearer $TOKEN"
# {"status":"success","items_ingested":60,"items_skipped":0,"new_products":60,"changed_products":0,"source_pages":3,"duration_ms":4284}

# 3. Filter and paginate (the total comes in the X-Total-Count header)
curl -i "localhost:8000/catalog/products?min_price=20&max_price=30&limit=5"
curl -s "localhost:8000/catalog/products?search=attic"

# 4. History of one product, and every change since a date
curl -s localhost:8000/catalog/products/1/history
curl -s "localhost:8000/catalog/changes?since=2026-12-01T00:00:00Z"

# 5. Sync again: pages come from the cache for an hour, unless you ask to refresh them
curl -s -X POST "localhost:8000/catalog/sync?refresh=true" -H "Authorization: Bearer $TOKEN"
curl -s localhost:8000/catalog/syncs
```

On my computer the first sync takes a little over 4 seconds, of which 1.5 are the polite delay. With the pages cached it takes about 50 ms.

## Endpoints

| Method | Path | Token | Description |
|---|---|---|---|
| `GET` | `/health` | | Reads the database; `503` if it cannot |
| `POST` | `/auth/token` | | Exchanges the credentials for a token |
| `POST` | `/catalog/sync` | yes | Reads the catalog. `?refresh=true` skips the cache |
| `GET` | `/catalog/syncs` | | Latest runs, including partial and failed ones |
| `GET` | `/catalog/products` | | Filters: `min_price`, `max_price`, `search`, `limit`, `offset` |
| `GET` | `/catalog/products/{id}` | | One product |
| `DELETE` | `/catalog/products/{id}` | yes | Deletes a product and its history |
| `GET` | `/catalog/products/{id}/history` | | Every price and stock state, oldest first |
| `GET` | `/catalog/changes` | | Price and stock changes, newest first. Filters: `since` (ISO 8601), `limit` |

## Configuration

Set these in `.env` (start from [`.env.example`](.env.example)) or as environment variables.

| Variable | Default | Purpose |
|---|---|---|
| `JWT_SECRET` | random | Signing key. If you leave it empty, tokens stop working when the API restarts |
| `JWT_EXPIRE_MINUTES` | `30` | Token lifetime |
| `API_USERNAME` / `API_PASSWORD` | `admin` / `change-me` | Credentials for `/auth/token`. The API logs a warning while the password is the default one |
| `DATABASE_FILE` | `competitor_data.db` | SQLite file |
| `CACHE_DIR` | `cache` | Cached pages |
| `CACHE_TTL_SECONDS` | `3600` | How long a cached page is reused |

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
ruff check . && ruff format --check .
```

The 38 tests run without a network: the crawler reads pages built in memory. They cover tokens (missing, malformed, expired, signed with another key), the sync with its failures and simultaneous requests, history and changes, the cache, page encoding, filters and pagination, and the upgrade of a v1.0 database.

On every pull request, CI runs them on Python 3.11 and 3.14, then builds the Docker image and checks that it answers. Version tags publish the image to GitHub Container Registry.

## Limits

- The parser reads the markup of books.toscrape.com. Another store needs its own selectors.
- The sync runs inside the request. To schedule it, call `POST /catalog/sync` from cron or a CI job.
- There is one user, set in the environment, and no limit on login attempts. Put a reverse proxy with rate limiting in front before exposing it.
- SQLite and the one-sync-at-a-time lock assume a single process. Several replicas would need PostgreSQL and a shared lock.

## License

[MIT](LICENSE) © 2026 Braian Leonel Wolkowyski. More projects in [my profile](https://github.com/wolkowyski).
