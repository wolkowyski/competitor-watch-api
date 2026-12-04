"""Loads five sample products without touching the network, for a quick look at the query endpoints."""

from dotenv import load_dotenv

load_dotenv()

from database import connect, init_db  # noqa: E402
from scraper import now_iso, store_products  # noqa: E402

PAGE = "https://books.toscrape.com/catalogue/page-1.html"
SAMPLE = [
    ("A Light in the Attic", "a-light-in-the-attic_1000", "£51.77", "Three"),
    ("Tipping the Velvet", "tipping-the-velvet_999", "£53.74", "One"),
    ("Soumission", "soumission_998", "£50.10", "One"),
    ("Sharp Objects", "sharp-objects_997", "£47.82", "Four"),
    ("Sapiens: A Brief History of Humankind", "sapiens-a-brief-history-of-humankind_996", "£54.23", "Five"),
]


def run_seed() -> None:
    init_db()
    products = [
        {
            "title": title,
            "product_url": f"https://books.toscrape.com/catalogue/{slug}/index.html",
            "price_text": price,
            "price_gbp": float(price.lstrip("£")),
            "availability_text": "In stock",
            "rating_text": rating,
            "source_page": PAGE,
        }
        for title, slug, price, rating in SAMPLE
    ]
    with connect() as conn:
        new, _ = store_products(conn, products, now_iso())
    print(f"Seeded {new} new sample products ({len(products) - new} were already there).")


if __name__ == "__main__":
    run_seed()
