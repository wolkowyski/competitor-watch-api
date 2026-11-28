"""JWT authentication: issues signed, expiring tokens and validates them."""
import hmac
import logging
import os
import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

logger = logging.getLogger("competitorwatch.auth")

ALGORITHM = "HS256"
ISSUER = "competitor-watch-api"

JWT_SECRET = os.getenv("JWT_SECRET")
if not JWT_SECRET:
    # Without a configured secret, a random one is generated per process:
    # tokens stay valid only until the server restarts.
    JWT_SECRET = secrets.token_urlsafe(32)
    logger.warning("JWT_SECRET is not set; using a random secret for this process")

JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "30"))
API_USERNAME = os.getenv("API_USERNAME", "admin")
API_PASSWORD = os.getenv("API_PASSWORD", "change-me")

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={"error": message},
        headers={"WWW-Authenticate": "Bearer"},
    )


def check_credentials(username: str, password: str) -> bool:
    # compare_digest avoids leaking how many characters matched through timing
    user_ok = hmac.compare_digest(username.encode(), API_USERNAME.encode())
    pass_ok = hmac.compare_digest(password.encode(), API_PASSWORD.encode())
    return user_ok and pass_ok


def create_access_token(subject: str, expires_minutes: Optional[int] = None) -> str:
    now = datetime.now(timezone.utc)
    minutes = JWT_EXPIRE_MINUTES if expires_minutes is None else expires_minutes
    payload = {
        "sub": subject,
        "iss": ISSUER,
        "iat": now,
        "exp": now + timedelta(minutes=minutes),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def verify_jwt_token(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> dict:
    """FastAPI dependency: returns the token claims or responds 401."""
    if not credentials or not credentials.credentials:
        raise _unauthorized("Authorization Bearer token required")
    try:
        return jwt.decode(
            credentials.credentials,
            JWT_SECRET,
            algorithms=[ALGORITHM],
            issuer=ISSUER,
            options={"require": ["exp", "iat", "sub"]},
        )
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Token expired")
    except jwt.InvalidTokenError:
        raise _unauthorized("Invalid authorization token")
