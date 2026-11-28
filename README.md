# CompetitorWatch API

[![Tests](https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml/badge.svg)](https://github.com/wolkowyski/competitor-watch-api/actions/workflows/tests.yml)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.100+-009688.svg?style=flat&logo=FastAPI&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.10+-3776AB.svg?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **FlyRank Backend AI Engineering Track — Capstone Project: Your 10x Solution**
> *Author: Braian Wolkowyski*

A REST API that ingests a competitor's product catalog, normalizes prices and stock, caches the raw pages and stores everything in SQLite, so the catalog can be queried and filtered instead of checked by hand.

---

## 1. Problem Statement & The 10x Claim

### The Problem
E-commerce sellers spend hours every week checking competitor websites by hand, copying changing prices into fragile spreadsheets and verifying stock status one product at a time. That work is slow, error-prone and does not scale past a handful of items.

### The 10x Claim
**CompetitorWatch API** replaces that manual audit with one authenticated API call that ingests, validates, caches and indexes 60 catalog items in **a few seconds** (about 3–5 s on a first run, 1.5 s of which is the deliberate delay between requests) and in **under 50 ms** when the pages are already cached. Checking 60 products by hand takes well over an hour, so the speed-up is far beyond 10x, at $0 operational cost.

> **Demo target:** the scraper reads [books.toscrape.com](https://books.toscrape.com), a public sandbox built for scraping practice, which stands in for a competitor's store.

---

## 2. Program Concepts Implemented (5 Core Concepts)

| # | Concept | Implementation in Code |
|---|---|---|
| 1 | **API Endpoints** | REST routes (`/auth/token`, `/catalog/sync`, `/catalog/products`, `/health`) with status codes (200, 201, 204, 401, 404), Pydantic schemas and Swagger UI at `/docs`. |
| 2 | **Database Persistence** | SQLite storage (`competitor_data.db`) for products and sync audit logs. Re-syncing upserts by product URL, so ids stay stable and prices are updated in place. |
| 3 | **Authentication** | `POST /auth/token` exchanges credentials for a **signed JWT (HS256)** with issuer, issued-at and expiration claims ([`auth.py`](auth.py)). The `verify_jwt_token` dependency validates the signature and expiry on the ingestion and deletion routes. |
| 4 | **Caching** | Local disk cache (`cache/*.html`) that drops repeated outbound fetches from seconds to milliseconds. |
| 5 | **Web Scraping Pipeline (Swap 1)** | Polite crawler that follows pagination across 3 catalog pages (60 products) with a 500 ms delay and an identifying User-Agent. |

*Swap Justification:* Background Jobs swapped for Web Scraping Pipeline because the core architectural value is transforming external web data into structured relational schemas on demand.

---

## 3. Five-Minute Demo Path (Quick Start)

### Installation
```bash
# 1. Clone repository
git clone https://github.com/wolkowyski/competitor-watch-api.git
cd competitor-watch-api

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create .env from the example and set JWT_SECRET, API_USERNAME and API_PASSWORD
cp .env.example .env

# 4. Start the server
uvicorn main:app --reload --port 8000
```

Interactive documentation is available at [http://localhost:8000/docs](http://localhost:8000/docs). Use the **Authorize** button with the token from step 3 below.

---

### Step-by-Step Verification with curl

#### Step 1: Health Check
```bash
curl -i http://localhost:8000/health
```
```http
HTTP/1.1 200 OK
{"status":"healthy","database":"connected"}
```

#### Step 2: Test Authentication Barrier (Unauthorized)
```bash
curl -i -X POST http://localhost:8000/catalog/sync
```
```http
HTTP/1.1 401 Unauthorized
{"detail":{"error":"Authorization Bearer token required"}}
```

#### Step 3: Get a JWT
```bash
curl -s -X POST http://localhost:8000/auth/token \
  -H "Content-Type: application/json" \
  -d '{"username": "admin", "password": "change-me"}'
```
```json
{"access_token":"eyJhbGciOiJIUzI1NiIs...","token_type":"bearer","expires_in":1800}
```

#### Step 4: Trigger Ingestion with the Bearer Token
```bash
TOKEN=<access_token from step 3>
curl -i -X POST http://localhost:8000/catalog/sync -H "Authorization: Bearer $TOKEN"
```
```http
HTTP/1.1 201 Created
{"status":"success","items_ingested":60,"source_pages":3,"duration_ms":4626}
```
Run it again and `duration_ms` drops to a few dozen milliseconds, because the pages come from the cache.

#### Step 5: Query Catalog with Price Filter
```bash
curl -s "http://localhost:8000/catalog/products?max_price=20.0"
curl -s "http://localhost:8000/catalog/products?search=attic"
```

#### Step 6: Test Persistence Across Restart
Kill the server (`Ctrl + C`), restart it and query product #1:
```bash
curl -i http://localhost:8000/catalog/products/1
```
The data is preserved in SQLite across restarts, and product #1 keeps its id after any number of re-syncs.

---

## 4. Instant Seed Script (Alternative)
To query the database without running network ingestion:
```bash
python seed.py
```

---

## 5. Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -v
```

[`tests/test_api.py`](tests/test_api.py) runs the whole API against an in-memory copy of the catalog pages, so it never touches the network. It covers the login flow, rejected tokens (missing, malformed, expired, signed with another secret), ingestion across pages, stable ids on re-sync, filters, and the protected delete. GitHub Actions runs it on Python 3.10 and 3.13 on every push.

---

## 6. Security & Architecture
- **Zero Secrets in Git:** `JWT_SECRET` and the API credentials live in `.env` (gitignored); only `.env.example` is committed. If `JWT_SECRET` is missing, a random secret is generated at startup, so tokens are valid only until the server restarts.
- **Expiring, signed tokens:** tokens are HS256 JWTs that expire after `JWT_EXPIRE_MINUTES` (30 by default). Credentials are compared in constant time.
- **Polite Bot Behavior:** identifies itself as `CompetitorWatchBot/1.0` and waits 500 ms between requests.

| File | Responsibility |
|---|---|
| [`main.py`](main.py) | FastAPI app and routes |
| [`auth.py`](auth.py) | JWT issuing and validation |
| [`scraper.py`](scraper.py) | Polite crawler, disk cache and upsert into SQLite |
| [`database.py`](database.py) | SQLite connection and schema |
| [`models.py`](models.py) | Pydantic request and response models |
| [`seed.py`](seed.py) | Offline sample data |

---

## License

[MIT](LICENSE) © 2026 Braian Wolkowyski.

Part of [Braian Wolkowyski](https://github.com/wolkowyski)'s portfolio.
