"""Every query on products, price history and sync runs."""

import sqlite3

PRODUCT_COLUMNS = "id, title, product_url, price_text, price_gbp, availability_text, rating_text, fetched_at"


def store_products(conn: sqlite3.Connection, products: list[dict], observed_at: str) -> tuple[int, int]:
    """Upserts products keyed on product_url and records a history row when price or stock changes.

    Returns (new_products, changed_products). Ids stay stable across re-syncs.
    """
    new, changed = 0, 0
    for product in products:
        row = {**product, "fetched_at": observed_at}
        current = conn.execute(
            "SELECT id, price_gbp, availability_text FROM products WHERE product_url = :product_url", row
        ).fetchone()

        if current is None:
            product_id = conn.execute(
                """INSERT INTO products (title, product_url, price_text, price_gbp, availability_text,
                                         rating_text, source_page, fetched_at)
                   VALUES (:title, :product_url, :price_text, :price_gbp, :availability_text,
                           :rating_text, :source_page, :fetched_at)""",
                row,
            ).lastrowid
            new += 1
        else:
            product_id = current["id"]
            conn.execute(
                """UPDATE products SET title = :title, price_text = :price_text, price_gbp = :price_gbp,
                                       availability_text = :availability_text, rating_text = :rating_text,
                                       source_page = :source_page, fetched_at = :fetched_at
                   WHERE product_url = :product_url""",
                row,
            )
            if (current["price_gbp"], current["availability_text"]) == (row["price_gbp"], row["availability_text"]):
                continue
            changed += 1

        conn.execute(
            "INSERT INTO price_history (product_id, price_gbp, availability_text, observed_at) VALUES (?, ?, ?, ?)",
            (product_id, row["price_gbp"], row["availability_text"], observed_at),
        )
    return new, changed


def find_products(
    conn: sqlite3.Connection,
    *,
    min_price: float | None,
    max_price: float | None,
    search: str | None,
    limit: int,
    offset: int,
) -> tuple[int, list[sqlite3.Row]]:
    """Returns (total matches, requested page)."""
    where, params = ["1 = 1"], []
    if max_price is not None:
        where.append("price_gbp <= ?")
        params.append(max_price)
    if min_price is not None:
        where.append("price_gbp >= ?")
        params.append(min_price)
    if search:
        where.append("instr(lower(title), lower(?)) > 0")  # unlike LIKE, "%" and "_" have no special meaning
        params.append(search.strip())
    condition = " AND ".join(where)

    total = conn.execute(f"SELECT count(*) FROM products WHERE {condition}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT {PRODUCT_COLUMNS} FROM products WHERE {condition} ORDER BY id LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return total, rows


def get_product(conn: sqlite3.Connection, product_id: int) -> sqlite3.Row | None:
    return conn.execute(f"SELECT {PRODUCT_COLUMNS} FROM products WHERE id = ?", (product_id,)).fetchone()


def delete_product(conn: sqlite3.Connection, product_id: int) -> bool:
    """Deletes the product and, by cascade, its history. False when it did not exist."""
    return conn.execute("DELETE FROM products WHERE id = ?", (product_id,)).rowcount > 0


def price_history(conn: sqlite3.Connection, product_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT price_gbp, availability_text, observed_at FROM price_history
           WHERE product_id = ? ORDER BY observed_at, id""",
        (product_id,),
    ).fetchall()


def price_changes(conn: sqlite3.Connection, since_iso: str | None, limit: int) -> list[sqlite3.Row]:
    """Pairs each history row with the previous one of the same product. First sightings are not changes."""
    return conn.execute(
        """WITH ordered AS (
               SELECT h.id, h.product_id, p.title, h.price_gbp, h.availability_text, h.observed_at,
                      LAG(h.price_gbp) OVER w AS previous_price_gbp,
                      LAG(h.availability_text) OVER w AS previous_availability_text
               FROM price_history h JOIN products p ON p.id = h.product_id
               WINDOW w AS (PARTITION BY h.product_id ORDER BY h.observed_at, h.id)
           )
           SELECT product_id, title, previous_price_gbp, price_gbp,
                  previous_availability_text, availability_text, observed_at
           FROM ordered
           WHERE previous_price_gbp IS NOT NULL AND (? IS NULL OR observed_at > ?)
           ORDER BY observed_at DESC, id DESC
           LIMIT ?""",
        (since_iso, since_iso, limit),
    ).fetchall()


def log_sync(
    conn: sqlite3.Connection,
    *,
    timestamp: str,
    status: str,
    duration_ms: int,
    pages_read: int = 0,
    items_ingested: int = 0,
    new_products: int = 0,
    changed_products: int = 0,
    error: str | None = None,
) -> None:
    conn.execute(
        """INSERT INTO sync_logs (timestamp, status, duration_ms, pages_read, items_ingested,
                                  new_products, changed_products, error)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (timestamp, status, duration_ms, pages_read, items_ingested, new_products, changed_products, error),
    )


def recent_syncs(conn: sqlite3.Connection, limit: int) -> list[sqlite3.Row]:
    return conn.execute(
        """SELECT id, timestamp, status, duration_ms, pages_read, items_ingested,
                  new_products, changed_products, error
           FROM sync_logs ORDER BY id DESC LIMIT ?""",
        (limit,),
    ).fetchall()
