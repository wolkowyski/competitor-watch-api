from pathlib import Path

import jwt
import pytest
from conftest import JWT_SECRET, login

from app import config
from app.auth import create_access_token


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"
    assert r.json()["database"] == "connected"


def test_health_answers_503_when_the_database_cannot_be_read(client):
    Path(config.DATABASE_FILE).write_bytes(b"not a database" * 100)
    r = client.get("/health")
    assert r.status_code == 503
    assert r.json()["database"] == "disconnected"


def test_login_returns_signed_jwt(client):
    r = login(client)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    claims = jwt.decode(
        body["access_token"],
        JWT_SECRET,
        algorithms=["HS256"],
        issuer="competitor-watch-api",
    )
    assert claims["sub"] == "tester"
    assert claims["exp"] > claims["iat"]


def test_login_with_wrong_password_is_rejected(client):
    assert login(client, password="wrong").status_code == 401


def test_sync_requires_token(client):
    r = client.post("/catalog/sync")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize(
    "token",
    [
        "secret_anything",  # used to be accepted by a prefix check
        "secret_demo_jwt_token_2026",  # the old hard-coded token
        "not-a-jwt",
    ],
)
def test_invalid_tokens_are_rejected(client, token):
    r = client.post("/catalog/sync", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_token_signed_with_another_secret_is_rejected(client):
    forged = jwt.encode(
        {"sub": "tester", "iss": "competitor-watch-api", "iat": 0, "exp": 4102444800},
        "another-secret-of-similar-length-1234",
        algorithm="HS256",
    )
    r = client.post("/catalog/sync", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401


def test_expired_token_is_rejected(client):
    expired = create_access_token("tester", expires_minutes=-1)
    r = client.post("/catalog/sync", headers={"Authorization": f"Bearer {expired}"})
    assert r.status_code == 401
    assert r.json()["detail"]["error"] == "Token expired"
