<div align="center">

<img src="docs/img/logo.svg" alt="CompetitorWatch" width="110">

# CompetitorWatch API

**Reads the catalog of a competitor and remembers every price and stock change.**

A REST API made with FastAPI and SQLite. One call reads the store, and another one answers<br>what changed since Monday, with the price before and after.

<a href="#on-windows"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/en/download-windows-dark.svg"><img src="docs/img/en/download-windows-light.svg" alt="Install on Windows" height="46"></picture></a>
<a href="#on-linux-and-macos"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/en/download-linux-dark.svg"><img src="docs/img/en/download-linux-light.svg" alt="Install on Linux" height="46"></picture></a>

<a href="https://github.com/wolkowyski/competitor-watch-api/releases/latest"><img src="https://img.shields.io/github/v/release/wolkowyski/competitor-watch-api?style=flat-square&color=2f81f7&label=version" alt="version"></a>
<a href="https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/wolkowyski/competitor-watch-api/tests.yml?branch=main&style=flat-square&label=tests" alt="tests"></a>
<a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-6e7681?style=flat-square" alt="license: MIT"></a>

<img src="https://img.shields.io/badge/Python%203.11%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+">
<img src="https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI">
<img src="https://img.shields.io/badge/Pydantic-E92063?style=flat-square&logo=pydantic&logoColor=white" alt="Pydantic">
<img src="https://img.shields.io/badge/SQLite-0F80CC?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite">
<img src="https://img.shields.io/badge/Beautiful%20Soup-5A6B73?style=flat-square" alt="Beautiful Soup">
<img src="https://img.shields.io/badge/JWT-444444?style=flat-square&logo=jsonwebtokens&logoColor=white" alt="JWT">
<img src="https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white" alt="Docker">
<img src="https://img.shields.io/badge/pytest-0A9EDC?style=flat-square&logo=pytest&logoColor=white" alt="pytest">
<img src="https://img.shields.io/badge/GitHub%20Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white" alt="GitHub Actions">

**English** · [Español](README.es.md)

[The problem](#-the-problem) &nbsp;·&nbsp;
[What it does](#-what-it-does) &nbsp;·&nbsp;
[Installation](#-installation) &nbsp;·&nbsp;
[Features](#-features) &nbsp;·&nbsp;
[Walkthrough](#-walkthrough) &nbsp;·&nbsp;
[Endpoints](#-endpoints) &nbsp;·&nbsp;
[How it works](#-how-it-works) &nbsp;·&nbsp;
[Limits](#-limits)

<picture>
  <source media="(max-width: 600px)" srcset="docs/img/demo-phone.webp">
  <img src="docs/img/demo.webp" alt="Swagger UI: a sync finds two changed prices, and /catalog/changes lists the price before and after of each one" width="100%">
</picture>

<sub>A sync finds two changed prices, and the API says which ones.</sub>

</div>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/problem-dark.svg"><img src="docs/img/icons/problem-light.svg" alt="" width="26" align="absmiddle"></picture> The problem

| <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/window-dark.svg"><img src="docs/img/icons/window-light.svg" alt="" width="36" align="absmiddle"></picture><br>Looking by hand takes too long | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/activity-dark.svg"><img src="docs/img/icons/activity-light.svg" alt="" width="36" align="absmiddle"></picture><br>Yesterday's price is gone | <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/limits-dark.svg"><img src="docs/img/icons/limits-light.svg" alt="" width="36" align="absmiddle"></picture><br>A wrong number is worse than none |
|:---:|:---:|:---:|
| To know the prices of a competitor you open each product and copy numbers into a spreadsheet. | The store only shows today's. Without somebody writing it down, nobody knows if it went up or down. | A page that does not load can look like a price of 0, or like a product that is gone. |

I built it as the capstone of the FlyRank Backend AI Engineering track ([v1.0.0](https://github.com/wolkowyski/competitor-watch-api/releases/tag/v1.0.0) is the version I submitted) and kept improving it. It reads [books.toscrape.com](https://books.toscrape.com), a public store made to practice this.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/what-dark.svg"><img src="docs/img/icons/what-light.svg" alt="" width="26" align="absmiddle"></picture> What it does

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/en/history-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/en/history-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/en/history-dark.svg">
  <img src="docs/img/en/history-light.svg" alt="The price of a book over eight daily syncs. It changes twice, and only three rows are saved" width="100%">
</picture>

Each **sync** goes through the pages of the store and compares every product with the last thing it knew. It saves a row only when the price or the stock is different, so reading the store every day does not fill the database with the same number. With those rows, the API answers how a product got to its price and what moved in the whole catalog since a date.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/install-dark.svg"><img src="docs/img/icons/install-light.svg" alt="" width="26" align="absmiddle"></picture> Installation

With Docker it is the same on every system. The image is published for each version:

```bash
docker run -p 8000:8000 -e API_PASSWORD=pick-one -v competitorwatch:/data ghcr.io/wolkowyski/competitor-watch-api:latest
```

Then open [localhost:8000/docs](http://localhost:8000/docs), where every route can be tried from the browser. Without Docker, it needs Python 3.11 or newer:

### On Windows

```powershell
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
copy .env.example .env
.venv\Scripts\python -m uvicorn app.main:app --reload
```

### On Linux and macOS

```bash
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --reload
```

> [!TIP]
> To try the queries without using the network, `python -m app.seed` loads five sample products.
>
> If another program uses port 8000, add `--port 8010` to the last command.

<details>
<summary><b>Settings</b></summary>

They go in `.env` or as environment variables. [`.env.example`](.env.example) has all of them.

| Variable | Default | What for |
|---|---|---|
| `JWT_SECRET` | random | Signs the tokens. Left empty, they stop working when the API restarts |
| `JWT_EXPIRE_MINUTES` | `30` | How long a token lasts |
| `API_USERNAME` and `API_PASSWORD` | `admin` and `change-me` | What `/auth/token` accepts. The API warns while the password is the default one |
| `DATABASE_FILE` | `competitor_data.db` | The SQLite file |
| `CACHE_DIR` | `cache` | Where the pages are kept |
| `CACHE_TTL_SECONDS` | `3600` | How long a page is used before asking for it again |

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/features-dark.svg"><img src="docs/img/icons/features-light.svg" alt="" width="26" align="absmiddle"></picture> Features

### What changed since Monday?

```bash
curl "localhost:8000/catalog/changes?since=2026-12-21"
```

```json
[
  {
    "product_id": 4,
    "title": "Sharp Objects",
    "previous_price_gbp": 47.82,
    "price_gbp": 52.1,
    "previous_availability_text": "In stock",
    "availability_text": "In stock",
    "observed_at": "2026-12-26T01:21:46+00:00"
  }
]
```

Each change comes with what it said before, newest first. It covers the price and the stock, so it also says when something sold out or came back. `/catalog/products/{id}/history` gives the whole story of a single product.

### What if a page does not load?

```json
{ "id": 3, "status": "PARTIAL", "pages_read": 1, "items_ingested": 20, "error": "Page 2 could not be fetched" }
{ "id": 4, "status": "FAILED",  "pages_read": 0, "items_ingested": 0,  "error": "Page 1 could not be fetched" }
```

It keeps what it read and says so. A sync that lost a page is `partial`, one that read nothing answers `502`, and both stay in `/catalog/syncs`. A product whose price cannot be read is skipped and counted, never saved as 0, and a missing rating is `null`.

### And also

<table><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/speed-dark.svg"><img src="docs/img/icons/speed-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>No&nbsp;hurry</b></td><td>Half a second between requests, one reading at a time, a name of its own and the pages kept for an hour.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/lock-dark.svg"><img src="docs/img/icons/lock-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Tokens</b></td><td>Reading is open. Syncing and deleting need a signed token that expires.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/features-dark.svg"><img src="docs/img/icons/features-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Filters</b></td><td>By price and by words of the title, in pages, with the total in a header.</td></tr><tr><td><picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/folder-dark.svg"><img src="docs/img/icons/folder-light.svg" alt="" width="22" align="absmiddle"></picture> &nbsp;<b>Old&nbsp;databases</b></td><td>One from version 1.0 is updated when the API starts, without losing its products.</td></tr></table>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/terminal-dark.svg"><img src="docs/img/icons/terminal-light.svg" alt="" width="26" align="absmiddle"></picture> Walkthrough

<details open>
<summary><b>Linux, macOS, Git Bash</b></summary>

```bash
# 1. A token, with the credentials of the example
TOKEN=$(curl -s -X POST localhost:8000/auth/token -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "change-me"}' | python3 -c "import sys, json; print(json.load(sys.stdin)['access_token'])")

# 2. Read the store: 3 pages, 60 products
curl -s -X POST localhost:8000/catalog/sync -H "Authorization: Bearer $TOKEN"

# 3. Filter. The total comes in the X-Total-Count header
curl -i "localhost:8000/catalog/products?min_price=20&max_price=30&limit=5"

# 4. The history of one, and every change
curl -s localhost:8000/catalog/products/1/history
curl -s localhost:8000/catalog/changes

# 5. Read it again now, without waiting for the hour of the cache
curl -s -X POST "localhost:8000/catalog/sync?refresh=true" -H "Authorization: Bearer $TOKEN"
```

</details>

<details>
<summary><b>PowerShell</b></summary>

```powershell
$api = "http://localhost:8000"
$login = @{ username = "admin"; password = "change-me" } | ConvertTo-Json
$token = (Invoke-RestMethod "$api/auth/token" -Method Post -ContentType application/json -Body $login).access_token
$auth = @{ Authorization = "Bearer $token" }

Invoke-RestMethod "$api/catalog/sync" -Method Post -Headers $auth
Invoke-RestMethod "$api/catalog/products?min_price=20&max_price=30&limit=5"
Invoke-RestMethod "$api/catalog/products/1/history"
Invoke-RestMethod "$api/catalog/changes"
Invoke-RestMethod "$api/catalog/sync?refresh=true" -Method Post -Headers $auth
```

</details>

The first reading takes about four seconds, one and a half of them waiting on purpose between pages. With the pages already kept, 50 ms.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/report-dark.svg"><img src="docs/img/icons/report-light.svg" alt="" width="26" align="absmiddle"></picture> Endpoints

| Route | What it does |
|---|---|
| **Token** | Exchanges the user and the password for a token<br>`POST /auth/token` |
| **Sync** | Reads the store. `refresh=true` skips the cache<br>`POST /catalog/sync` |
| **Syncs** | The last readings, with the partial and the failed ones<br>`GET /catalog/syncs` |
| **Products** | With `min_price`, `max_price`, `search`, `limit` and `offset`<br>`GET /catalog/products` |
| **Product** | One of them<br>`GET /catalog/products/{id}` |
| **Delete** | Deletes a product and its history<br>`DELETE /catalog/products/{id}` |
| **History** | Every price and stock it had, oldest first<br>`GET /catalog/products/{id}/history` |
| **Changes** | What changed, newest first. With `since` and `limit`<br>`GET /catalog/changes` |
| **Health** | Reads the database. `503` if it cannot<br>`GET /health` |

`POST /catalog/sync` and `DELETE` need the token.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/how-dark.svg"><img src="docs/img/icons/how-light.svg" alt="" width="26" align="absmiddle"></picture> How it works

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="docs/img/en/flow-phone-dark.svg">
  <source media="(max-width: 600px)" srcset="docs/img/en/flow-phone-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/img/en/flow-dark.svg">
  <img src="docs/img/en/flow-light.svg" alt="The routes call the scraper, which reads the store and hands the products to the catalog, the only one that talks to SQLite" width="100%">
</picture>

There is one store and one database, so the modules are plain functions that call each other. Products are recognized by their address: an id stays the same between readings. Everything a sync does is saved in one transaction, so a cut in the middle leaves the previous catalog.

`/catalog/changes` compares each row of the history with the one before it, with the SQL window function `LAG`. That is why no column has to repeat the old price.

<details>
<summary><b>The tables</b></summary>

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

</details>

<details>
<summary><b>What a sync does, step by step</b></summary>

```mermaid
flowchart TD
    A["POST /catalog/sync"] --> B["Get the page: from the cache<br/>if it is fresh, else from the site"]
    B -- ok --> C["Parse the products"]
    C -- "next page, up to 3" --> B
    B -- "fails on page 1" --> X["502, logged as FAILED"]
    B -- "fails later" --> P["Keep what was read,<br/>logged as PARTIAL"]
    C -- "last page" --> F{"Product<br/>already known?"}
    P --> F
    F -- no --> G["Insert it with its<br/>first history row"]
    F -- yes --> H{"Price or stock<br/>changed?"}
    H -- yes --> I["Update it and<br/>add a history row"]
    H -- no --> J["Update fetched_at"]
```

</details>

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/limits-dark.svg"><img src="docs/img/icons/limits-light.svg" alt="" width="26" align="absmiddle"></picture> Limits

- It reads the pages of books.toscrape.com. Another store needs its own selectors in `scraper.py`.
- The reading runs inside the request. To repeat it every day, call `POST /catalog/sync` from cron or the Task Scheduler.
- There is one user, and no limit of attempts to log in. Before opening it to the internet, put a proxy with a limit in front.
- SQLite and the one-reading-at-a-time lock are for a single process. Several copies would need PostgreSQL.
- The store never changes its prices. For the recording at the top, a local copy with two prices edited was used.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/dev-dark.svg"><img src="docs/img/icons/dev-light.svg" alt="" width="26" align="absmiddle"></picture> Contributing

```bash
python -m pip install -r requirements-dev.txt
python -m pytest
ruff check . && ruff format --check .
```

The tests do not use the network: the scraper reads pages made in memory. They cover the tokens, the readings with their failures, two readings at once, the history, the cache, the filters and the update of an old database. They run on Windows and Linux with every change, and the Docker image is built and asked for its health.

## <picture><source media="(prefers-color-scheme: dark)" srcset="docs/img/icons/license-dark.svg"><img src="docs/img/icons/license-light.svg" alt="" width="26" align="absmiddle"></picture> License

[MIT](LICENSE) © Braian Leonel Wolkowyski
