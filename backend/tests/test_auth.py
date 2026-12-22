"""
Authentication tests.

Covers:
- Registration: success, duplicate email, invalid email, weak password
- Login: success, wrong password, non-existent user
- JWT: valid token, invalid token, expired token
- Protected route without auth
"""

import pytest
from datetime import timedelta

from app.services.auth_service import create_access_token, decode_access_token, hash_password, verify_password


# ══════════════════════════════════════════════════════════════════════════════
# Registration
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_register_success(client):
    resp = await client.post("/api/auth/register", json={
        "name": "Alice",
        "email": "alice@example.com",
        "password": "StrongPass1",
    })
    assert resp.status_code == 201
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user_email"] == "alice@example.com"
    assert data["user_name"] == "Alice"


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    payload = {"name": "Bob", "email": "bob@example.com", "password": "StrongPass1"}
    r1 = await client.post("/api/auth/register", json=payload)
    assert r1.status_code == 201
    r2 = await client.post("/api/auth/register", json=payload)
    assert r2.status_code == 409
    assert "already exists" in r2.json()["detail"].lower()


@pytest.mark.asyncio
async def test_register_invalid_email(client):
    resp = await client.post("/api/auth/register", json={
        "name": "Charlie",
        "email": "not-an-email",
        "password": "StrongPass1",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_weak_password_too_short(client):
    resp = await client.post("/api/auth/register", json={
        "name": "Dave",
        "email": "dave@example.com",
        "password": "abc",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_weak_password_no_uppercase(client):
    resp = await client.post("/api/auth/register", json={
        "name": "Eve",
        "email": "eve@example.com",
        "password": "weakpass1",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_weak_password_no_digit(client):
    resp = await client.post("/api/auth/register", json={
        "name": "Frank",
        "email": "frank@example.com",
        "password": "NoDigitPass",
    })
    assert resp.status_code == 422


@pytest.mark.asyncio
async def test_register_name_too_short(client):
    resp = await client.post("/api/auth/register", json={
        "name": "A",
        "email": "short@example.com",
        "password": "StrongPass1",
    })
    assert resp.status_code == 422


# ══════════════════════════════════════════════════════════════════════════════
# Login
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_login_success(client):
    # Register first
    await client.post("/api/auth/register", json={
        "name": "Grace",
        "email": "grace@example.com",
        "password": "StrongPass1",
    })
    resp = await client.post("/api/auth/login", json={
        "email": "grace@example.com",
        "password": "StrongPass1",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "access_token" in data
    assert data["user_email"] == "grace@example.com"


@pytest.mark.asyncio
async def test_login_wrong_password(client):
    await client.post("/api/auth/register", json={
        "name": "Hank",
        "email": "hank@example.com",
        "password": "StrongPass1",
    })
    resp = await client.post("/api/auth/login", json={
        "email": "hank@example.com",
        "password": "WrongPass1",
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_login_nonexistent_user(client):
    resp = await client.post("/api/auth/login", json={
        "email": "ghost@example.com",
        "password": "StrongPass1",
    })
    assert resp.status_code == 401


# ══════════════════════════════════════════════════════════════════════════════
# JWT token tests
# ══════════════════════════════════════════════════════════════════════════════

def test_valid_token_decode():
    token = create_access_token({"sub": "42"})
    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == "42"


def test_invalid_token_decode():
    payload = decode_access_token("this.is.not.a.valid.jwt")
    assert payload is None


def test_tampered_token_decode():
    token = create_access_token({"sub": "1"})
    tampered = token[:-5] + "XXXXX"
    payload = decode_access_token(tampered)
    assert payload is None


def test_expired_token_decode():
    # Create a token that expired 1 second ago
    token = create_access_token({"sub": "1"}, expires_delta=timedelta(seconds=-1))
    payload = decode_access_token(token)
    assert payload is None


# ══════════════════════════════════════════════════════════════════════════════
# Password hashing
# ══════════════════════════════════════════════════════════════════════════════

def test_password_is_hashed():
    plain = "MySecret1"
    hashed = hash_password(plain)
    assert hashed != plain
    assert hashed.startswith("$2")  # bcrypt prefix


def test_password_verify_correct():
    plain = "MySecret1"
    hashed = hash_password(plain)
    assert verify_password(plain, hashed) is True


def test_password_verify_wrong():
    hashed = hash_password("CorrectPass1")
    assert verify_password("WrongPass1", hashed) is False


# ══════════════════════════════════════════════════════════════════════════════
# Protected route — /api/auth/me
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_me_authenticated(client):
    reg = await client.post("/api/auth/register", json={
        "name": "Iris",
        "email": "iris@example.com",
        "password": "StrongPass1",
    })
    token = reg.json()["access_token"]
    resp = await client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    assert resp.json()["email"] == "iris@example.com"


@pytest.mark.asyncio
async def test_me_unauthenticated(client):
    resp = await client.get("/api/auth/me")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_me_invalid_token(client):
    resp = await client.get("/api/auth/me", headers={"Authorization": "Bearer bad.token.here"})
    assert resp.status_code == 401
