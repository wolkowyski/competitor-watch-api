"""HTTP routes."""

from contextlib import asynccontextmanager
from datetime import UTC, datetime

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status

from app import __version__, config
from app.auth import check_credentials, create_access_token, verify_jwt_token
from app.database import connect, init_db
from app.models import (
    PriceChange,
    PricePoint,
    ProductOut,
    SyncLogOut,
    SyncSummary,
    TokenRequest,
    TokenResponse,
)
from app.scraper import SyncFailedError, run_polite_ingestion


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="CompetitorWatch API",
    description=(
        "Ingests a competitor's product catalog, normalizes prices and stock, "
        "and tracks every price and stock change over time."
    ),
    version=__version__,
    lifespan=lifespan,
)

PRODUCT_COLUMNS = "id, title, product_url, price_text, price_gbp, availability_text, rating_text, fetched_at"


def not_found(product_id: int) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Product #{product_id} not found")


@app.get("/", tags=["General"])
def read_root():
    return {
        "project": "CompetitorWatch API",
        "version": __version__,
        "docs": "/docs",
        "endpoints": [
            "/health",
            "/auth/token",
            "/catalog/sync",
            "/catalog/syncs",
            "/catalog/products",
            "/catalog/products/{id}/history",
            "/catalog/changes",
        ],
    }


@app.get("/health", tags=["General"])
def health_check():
    try:
        with connect() as conn:
            conn.execute("SELECT 1")
        db_status = "connected"
    except Exception:
        db_status = "disconnected"
    return {"status": "healthy", "database": db_status, "version": __version__}


@app.post("/auth/token", response_model=TokenResponse, tags=["Auth"])
def issue_token(body: TokenRequest):
    """Exchange the API credentials for a signed JWT that expires."""
    if not check_credentials(body.username, body.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "Invalid username or password"},
        )
    return TokenResponse(
        access_token=create_access_token(body.username),
        expires_in=config.JWT_EXPIRE_MINUTES * 60,
    )


@app.post(
    "/catalog/sync",
    status_code=status.HTTP_201_CREATED,
    response_model=SyncSummary,
    tags=["Catalog Ingestion"],
    dependencies=[Depends(verify_jwt_token)],
    responses={502: {"description": "The competitor site could not be reached"}},
)
def trigger_catalog_sync(
    refresh: bool = Query(False, description="Ignore the page cache and fetch every page again"),
):
    """Protected: crawls up to 3 catalog pages, upserts the products and records price and stock changes."""
    try:
        return run_polite_ingestion(max_pages=3, refresh=refresh)
    except SyncFailedError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail={"error": str(exc)}) from exc


@app.get("/catalog/syncs", response_model=list[SyncLogOut], tags=["Catalog Ingestion"])
def list_syncs(limit: int = Query(20, ge=1, le=100)):
    """Most recent sync runs first, including failed ones."""
    with connect() as conn:
        rows = conn.execute(
            """SELECT id, timestamp, status, duration_ms, pages_read, items_ingested,
                      new_products, changed_products, error
               FROM sync_logs ORDER BY id DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/catalog/products", response_model=list[ProductOut], tags=["Catalog Query"])
def list_products(
    response: Response,
    max_price: float | None = Query(None, ge=0, description="Only products at or below this price (GBP)"),
    min_price: float | None = Query(None, ge=0, description="Only products at or above this price (GBP)"),
    search: str | None = Query(None, description="Search products by title keyword"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
):
    """Public query endpoint with filters and pagination. The total count is in the X-Total-Count header."""
    where, params = ["1 = 1"], []
    if max_price is not None:
        where.append("price_gbp <= ?")
        params.append(max_price)
    if min_price is not None:
        where.append("price_gbp >= ?")
        params.append(min_price)
    if search:
        where.append("title LIKE ?")
        params.append(f"%{search.strip()}%")
    condition = " AND ".join(where)

    with connect() as conn:
        total = conn.execute(f"SELECT count(*) FROM products WHERE {condition}", params).fetchone()[0]
        rows = conn.execute(
            f"SELECT {PRODUCT_COLUMNS} FROM products WHERE {condition} ORDER BY id LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
    response.headers["X-Total-Count"] = str(total)
    return [dict(r) for r in rows]


@app.get("/catalog/products/{product_id}", response_model=ProductOut, tags=["Catalog Query"])
def get_product(product_id: int):
    """Retrieve details for a single competitor product."""
    with connect() as conn:
        row = conn.execute(f"SELECT {PRODUCT_COLUMNS} FROM products WHERE id = ?", (product_id,)).fetchone()
    if not row:
        raise not_found(product_id)
    return dict(row)


@app.get("/catalog/products/{product_id}/history", response_model=list[PricePoint], tags=["Price Tracking"])
def get_price_history(product_id: int):
    """Every observed price and stock state of a product, oldest first."""
    with connect() as conn:
        if not conn.execute("SELECT 1 FROM products WHERE id = ?", (product_id,)).fetchone():
            raise not_found(product_id)
        rows = conn.execute(
            """SELECT price_gbp, availability_text, observed_at FROM price_history
               WHERE product_id = ? ORDER BY observed_at, id""",
            (product_id,),
        ).fetchall()
    return [dict(r) for r in rows]


@app.get("/catalog/changes", response_model=list[PriceChange], tags=["Price Tracking"])
def list_changes(
    since: datetime | None = Query(None, description="Only changes observed after this instant (ISO 8601)"),
    limit: int = Query(50, ge=1, le=200),
):
    """Price and stock changes across the catalog, newest first. First sightings are not changes."""
    since_iso = None
    if since is not None:
        since_iso = (since if since.tzinfo else since.replace(tzinfo=UTC)).astimezone(UTC).isoformat(timespec="seconds")

    with connect() as conn:
        rows = conn.execute(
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
    return [dict(r) for r in rows]


@app.delete(
    "/catalog/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_jwt_token)],
    tags=["Catalog Query"],
)
def delete_product(product_id: int):
    """Protected: removes a product and its price history."""
    with connect() as conn:
        deleted = conn.execute("DELETE FROM products WHERE id = ?", (product_id,)).rowcount
    if not deleted:
        raise not_found(product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
