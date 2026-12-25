"""HTTP routes."""

import sqlite3
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Path, Query, Response, status

from app import __version__, catalog, config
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

SQLITE_MAX_INT = 2**63 - 1  # the driver raises OverflowError above this
ProductId = Annotated[int, Path(ge=1, le=SQLITE_MAX_INT)]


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


@app.get("/health", tags=["General"], responses={503: {"description": "The database cannot be read"}})
def health_check(response: Response):
    try:
        with connect() as conn:
            conn.execute("SELECT 1 FROM products LIMIT 1")
    except sqlite3.Error:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unhealthy", "database": "disconnected", "version": __version__}
    return {"status": "healthy", "database": "connected", "version": __version__}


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
    """Protected: crawls up to 3 catalog pages, upserts the products and records price and stock changes.

    The status is `partial` when a later page could not be read: what was read before it is kept.
    """
    try:
        return run_polite_ingestion(max_pages=3, refresh=refresh)
    except SyncFailedError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail={"error": str(exc)}) from exc


@app.get("/catalog/syncs", response_model=list[SyncLogOut], tags=["Catalog Ingestion"])
def list_syncs(limit: int = Query(20, ge=1, le=100)):
    """Most recent sync runs first, including failed ones."""
    with connect() as conn:
        return [dict(r) for r in catalog.recent_syncs(conn, limit)]


@app.get("/catalog/products", response_model=list[ProductOut], tags=["Catalog Query"])
def list_products(
    response: Response,
    max_price: float | None = Query(None, ge=0, description="Only products at or below this price (GBP)"),
    min_price: float | None = Query(None, ge=0, description="Only products at or above this price (GBP)"),
    search: str | None = Query(None, description="Search products by title keyword"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0, le=SQLITE_MAX_INT),
):
    """Public query endpoint with filters and pagination. The total count is in the X-Total-Count header."""
    with connect() as conn:
        total, rows = catalog.find_products(
            conn, min_price=min_price, max_price=max_price, search=search, limit=limit, offset=offset
        )
    response.headers["X-Total-Count"] = str(total)
    return [dict(r) for r in rows]


@app.get("/catalog/products/{product_id}", response_model=ProductOut, tags=["Catalog Query"])
def get_product(product_id: ProductId):
    """Retrieve details for a single competitor product."""
    with connect() as conn:
        row = catalog.get_product(conn, product_id)
    if not row:
        raise not_found(product_id)
    return dict(row)


@app.get("/catalog/products/{product_id}/history", response_model=list[PricePoint], tags=["Price Tracking"])
def get_price_history(product_id: ProductId):
    """Every observed price and stock state of a product, oldest first."""
    with connect() as conn:
        if not catalog.get_product(conn, product_id):
            raise not_found(product_id)
        return [dict(r) for r in catalog.price_history(conn, product_id)]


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
        return [dict(r) for r in catalog.price_changes(conn, since_iso, limit)]


@app.delete(
    "/catalog/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(verify_jwt_token)],
    tags=["Catalog Query"],
)
def delete_product(product_id: ProductId):
    """Protected: removes a product and its price history."""
    with connect() as conn:
        deleted = catalog.delete_product(conn, product_id)
    if not deleted:
        raise not_found(product_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
