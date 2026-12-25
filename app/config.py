"""Settings, read once from the environment (or from a .env file in development)."""

import logging
import os
import secrets

from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger("competitorwatch.config")

DATABASE_FILE = os.getenv("DATABASE_FILE", "competitor_data.db")
CACHE_DIR = os.getenv("CACHE_DIR", "cache")
# Cached pages older than this are fetched again, so a re-sync sees new prices
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    # Without a configured secret, a random one is generated per process:
    # tokens stay valid only until the server restarts.
    JWT_SECRET = secrets.token_urlsafe(32)
    logger.warning("JWT_SECRET is not set; using a random secret for this process")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "30"))
API_USERNAME = os.getenv("API_USERNAME", "admin")
DEFAULT_PASSWORD = "change-me"
API_PASSWORD = os.getenv("API_PASSWORD", DEFAULT_PASSWORD)
if API_PASSWORD == DEFAULT_PASSWORD:
    logger.warning("API_PASSWORD has its default value; change it before exposing the API")
