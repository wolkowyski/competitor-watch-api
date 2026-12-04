"""Polite crawler: fetches the catalog pages, parses products and stores them with their price history."""

import logging
import os
import re
import sqlite3
import time
from datetime import UTC, datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from database import connect

logger = logging.getLogger("competitorwatch.scraper")

CACHE_DIR = os.getenv("CACHE_DIR", "cache")
# Cached pages older than this are fetched again, so a re-sync sees new prices
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))
os.makedirs(CACHE_DIR, exist_ok=True)

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
USER_AGENT = "CompetitorWatchBot/1.1 (+https://github.com/wolkowyski/competitor-watch-api)"
REQUEST_DELAY = 0.5  # Polite delay between outbound calls
TIMEOUT = 10
RATINGS = {"One", "Two", "Three", "Four", "Five"}


class SyncFailedError(Exception):
    """No catalog page could be read: the source is down or unreachable."""


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def parse_price(text: str) -> float | None:
    """'£51.77' -> 51.77. None when there is no price, instead of a misleading 0.0."""
    match = re.search(r"\d+(?:\.\d+)?", text.replace(",", ""))
    return float(match.group()) if match else None


def fetch_html_cached(url: str, cache_key: str, refresh: bool = False) -> str | None:
    cache_path = os.path.join(CACHE_DIR, f"{cache_key}.html")
    if not refresh and os.path.exists(cache_path):
        age = time.time() - os.path.getmtime(cache_path)
        if age < CACHE_TTL_SECONDS:
            with open(cache_path, encoding="utf-8") as f:
                return f.read()

    time.sleep(REQUEST_DELAY)
    try:
        resp = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT)
    except requests.RequestException as exc:
        logger.warning("Fetching %s failed: %s", url, exc)
        return None
    if resp.status_code != 200:
        logger.warning("Fetching %s returned HTTP %s", url, resp.status_code)
        return None
    if "charset" not in resp.headers.get("Content-Type", "").lower():
        # Without a declared charset requests assumes ISO-8859-1 and "£" becomes "Â£"
        resp.encoding = resp.apparent_encoding
    with open(cache_path, "w", encoding="utf-8") as f:
        f.write(resp.text)
    return resp.text


def parse_page(html: str, page_url: str) -> tuple[list[dict], int, str | None]:
    """Returns (products, skipped, next_page_url)."""
    soup = BeautifulSoup(html, "html.parser")
    products, skipped = [], 0
    for pod in soup.select("article.product_pod"):
        link = pod.select_one("h3 > a")
        price_tag = pod.select_one("p.price_color")
        price = parse_price(price_tag.text) if price_tag else None
        if not link or price is None:
            skipped += 1
            continue

        rating_tag = pod.select_one("p.star-rating")
        rating_classes = set(rating_tag.get("class", [])) & RATINGS if rating_tag else set()
        avail_tag = pod.select_one("p.availability")

        products.append(
            {
                "title": link.get("title") or link.text.strip(),
                "product_url": urljoin(page_url, link["href"]),
                "price_text": price_tag.text.strip(),
                "price_gbp": price,
                "availability_text": avail_tag.text.strip() if avail_tag else "Unknown",
                "rating_text": rating_classes.pop() if rating_classes else None,
                "source_page": page_url,
            }
        )

    next_link = soup.select_one("li.next > a")
    return products, skipped, urljoin(page_url, next_link["href"]) if next_link else None


def store_products(conn: sqlite3.Connection, products: list[dict], observed_at: str) -> tuple[int, int]:
    """Upserts products keyed on product_url and records a history row when price or stock changes.

    Returns (new_products, changed_products). Ids stay stable across re-syncs.
    """
    new, changed = 0, 0
    for p in products:
        current = conn.execute(
            "SELECT id, price_gbp, availability_text FROM products WHERE product_url = ?", (p["product_url"],)
        ).fetchone()

        if current is None:
            product_id = conn.execute(
                """INSERT INTO products (title, product_url, price_text, price_gbp, availability_text,
                                         rating_text, source_page, fetched_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    p["title"],
                    p["product_url"],
                    p["price_text"],
                    p["price_gbp"],
                    p["availability_text"],
                    p["rating_text"],
                    p["source_page"],
                    observed_at,
                ),
            ).lastrowid
            new += 1
        else:
            product_id = current["id"]
            conn.execute(
                """UPDATE products SET title = ?, price_text = ?, price_gbp = ?, availability_text = ?,
                                       rating_text = ?, source_page = ?, fetched_at = ?
                   WHERE id = ?""",
                (
                    p["title"],
                    p["price_text"],
                    p["price_gbp"],
                    p["availability_text"],
                    p["rating_text"],
                    p["source_page"],
                    observed_at,
                    product_id,
                ),
            )
            if current["price_gbp"] == p["price_gbp"] and current["availability_text"] == p["availability_text"]:
                continue
            changed += 1

        conn.execute(
            "INSERT INTO price_history (product_id, price_gbp, availability_text, observed_at) VALUES (?, ?, ?, ?)",
            (product_id, p["price_gbp"], p["availability_text"], observed_at),
        )
    return new, changed


def run_polite_ingestion(max_pages: int = 3, refresh: bool = False) -> dict:
    start = time.perf_counter()
    url: str | None = START_URL
    products, skipped, pages_read = [], 0, 0

    for page_number in range(1, max_pages + 1):
        if url is None:
            break
        html = fetch_html_cached(url, f"page_{page_number}", refresh=refresh)
        if html is None:
            break
        pages_read += 1
        page_products, page_skipped, url = parse_page(html, url)
        products += page_products
        skipped += page_skipped

    observed_at = now_iso()
    with connect() as conn:
        if pages_read == 0:
            duration_ms = int((time.perf_counter() - start) * 1000)
            conn.execute(
                """INSERT INTO sync_logs (timestamp, duration_ms, items_ingested, status, pages_read, error)
                   VALUES (?, ?, 0, 'FAILED', 0, ?)""",
                (observed_at, duration_ms, "No catalog page could be fetched"),
            )
        else:
            new, changed = store_products(conn, products, observed_at)
            duration_ms = int((time.perf_counter() - start) * 1000)
            conn.execute(
                """INSERT INTO sync_logs (timestamp, duration_ms, items_ingested, status, pages_read,
                                          new_products, changed_products)
                   VALUES (?, ?, ?, 'COMPLETED', ?, ?, ?)""",
                (observed_at, duration_ms, len(products), pages_read, new, changed),
            )

    if pages_read == 0:
        raise SyncFailedError("No catalog page could be fetched")

    return {
        "status": "success",
        "items_ingested": len(products),
        "items_skipped": skipped,
        "new_products": new,
        "changed_products": changed,
        "source_pages": pages_read,
        "duration_ms": duration_ms,
    }
