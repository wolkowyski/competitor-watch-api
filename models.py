"""Pydantic request and response models."""

from pydantic import BaseModel


class ProductOut(BaseModel):
    id: int
    title: str
    product_url: str
    price_text: str
    price_gbp: float
    availability_text: str
    rating_text: str | None = None
    fetched_at: str


class PricePoint(BaseModel):
    price_gbp: float
    availability_text: str
    observed_at: str


class PriceChange(BaseModel):
    product_id: int
    title: str
    previous_price_gbp: float
    price_gbp: float
    previous_availability_text: str
    availability_text: str
    observed_at: str


class SyncSummary(BaseModel):
    status: str
    items_ingested: int
    items_skipped: int
    new_products: int
    changed_products: int
    source_pages: int
    duration_ms: int


class SyncLogOut(BaseModel):
    id: int
    timestamp: str
    status: str
    duration_ms: int
    pages_read: int
    items_ingested: int
    new_products: int
    changed_products: int
    error: str | None = None


class TokenRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
