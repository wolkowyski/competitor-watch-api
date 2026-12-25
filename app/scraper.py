"""Polite crawler: fetches the catalog pages, parses the products and hands them over to be stored."""

import logging
import os
import re
import threading
import time
from datetime import UTC, datetime
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from app import __version__, catalog, config
from app.database import connect

logger = logging.getLogger("competitorwatch.scraper")

START_URL = "https://books.toscrape.com/catalogue/page-1.html"
USER_AGENT = f"CompetitorWatchBot/{__version__} (+https://github.com/wolkowyski/competitor-watch-api)"
REQUEST_DELAY = 0.5  # Polite delay between outbound calls
TIMEOUT = 10
RATINGS = {"One", "Two", "Three", "Four", "Five"}
# One crawl at a time: overlapping syncs would multiply the load on the site and insert the same products twice
SYNC_LOCK = threading.Lock()


class SyncFailedError(Exception):
    """No catalog page could be read: the source is down or unreachable."""


def now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def parse_price(text: str) -> float | None:
    """'£51.77' -> 51.77. None when there is no price, instead of a misleading 0.0."""
    match = re.search(r"\d+(?:\.\d+)?", text.replace(",", ""))
    return float(match.group()) if match else None


def fetch_html_cached(url: str, cache_key: str, refresh: bool = False) -> str | None:
    cache_path = os.path.join(config.CACHE_DIR, f"{cache_key}.html")
    if not refresh and os.path.exists(cache_path):
        age = time.time() - os.path.getmtime(cache_path)
        if age < config.CACHE_TTL_SECONDS:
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
    os.makedirs(config.CACHE_DIR, exist_ok=True)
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


def run_polite_ingestion(max_pages: int = 3, refresh: bool = False) -> dict:
    with SYNC_LOCK:
        return _ingest(max_pages, refresh)


def _ingest(max_pages: int, refresh: bool) -> dict:
    start = time.perf_counter()
    url: str | None = START_URL
    products, skipped, pages_read, error = [], 0, 0, None

    for page_number in range(1, max_pages + 1):
        html = fetch_html_cached(url, f"page_{page_number}", refresh=refresh)
        if html is None:
            error = f"Page {page_number} could not be fetched"
            break
        pages_read += 1
        page_products, page_skipped, url = parse_page(html, url)
        products += page_products
        skipped += page_skipped
        if url is None:
            break

    if pages_read == 0:
        status = "FAILED"
    else:
        status = "PARTIAL" if error else "COMPLETED"

    observed_at = now_iso()
    with connect() as conn:
        new, changed = catalog.store_products(conn, products, observed_at)
        duration_ms = int((time.perf_counter() - start) * 1000)
        catalog.log_sync(
            conn,
            timestamp=observed_at,
            status=status,
            duration_ms=duration_ms,
            pages_read=pages_read,
            items_ingested=len(products),
            new_products=new,
            changed_products=changed,
            error=error,
        )

    if status == "FAILED":
        raise SyncFailedError("No catalog page could be fetched")

    return {
        "status": "partial" if error else "success",
        "items_ingested": len(products),
        "items_skipped": skipped,
        "new_products": new,
        "changed_products": changed,
        "source_pages": pages_read,
        "duration_ms": duration_ms,
    }
