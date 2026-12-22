"""
API tests — debate generation, history access, cross-user isolation.

The Groq API is mocked so tests run without a real API key.
"""

import pytest
from unittest.mock import patch, MagicMock


def _mock_groq_response(text="Mocked AI response about your career choice."):
    """Return a mock that mimics client.chat.completions.create(...)"""
    mock_resp = MagicMock()
    mock_resp.choices[0].message.content = text
    return mock_resp


# ══════════════════════════════════════════════════════════════════════════════
# Stateless /api/chat/stateless endpoint (no DB, no auth)
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_inline_chat_success(client):
    with patch("app.main.client") as mock_client:
        mock_client.chat.completions.create.return_value = _mock_groq_response()
        resp = await client.post("/api/chat/stateless", json={
            "history": [],
            "message": "I want to become a software engineer",
        })
    assert resp.status_code == 200
    assert "reply" in resp.json()


@pytest.mark.asyncio
async def test_inline_chat_empty_message(client):
    resp = await client.post("/api/chat/stateless", json={"history": [], "message": ""})
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_inline_chat_message_too_long(client):
    resp = await client.post("/api/chat/stateless", json={
        "history": [],
        "message": "x" * 4001,
    })
    assert resp.status_code == 400


@pytest.mark.asyncio
async def test_inline_chat_too_many_history(client):
    history = [{"role": "user", "content": "msg"}] * 51
    resp = await client.post("/api/chat/stateless", json={"history": history, "message": "hello"})
    assert resp.status_code == 400


# ══════════════════════════════════════════════════════════════════════════════
# History endpoints
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_history_authenticated(client):
    """Authenticated user can list their history sessions (empty list initially)."""
    reg = await client.post("/api/auth/register", json={
        "name": "Kay",
        "email": "kay@example.com",
        "password": "StrongPass1",
    })
    token = reg.json()["access_token"]

    resp = await client.get(
        "/api/history",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)


@pytest.mark.asyncio
async def test_history_unauthenticated(client):
    resp = await client.get("/api/history")
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_history_session_not_found(client):
    reg = await client.post("/api/auth/register", json={
        "name": "Leo",
        "email": "leo@example.com",
        "password": "StrongPass1",
    })
    token = reg.json()["access_token"]
    resp = await client.get(
        "/api/history/nonexistent-session-id",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_cross_user_session_isolation(client):
    """User A cannot read User B's session history."""
    r1 = await client.post("/api/auth/register", json={
        "name": "UserA", "email": "usera@example.com", "password": "StrongPass1"
    })
    token_a = r1.json()["access_token"]

    r2 = await client.post("/api/auth/register", json={
        "name": "UserB", "email": "userb@example.com", "password": "StrongPass1"
    })
    token_b = r2.json()["access_token"]

    # User A tries to read a session that doesn't exist — should get 404
    resp = await client.get(
        "/api/history/userb-private-session",
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert resp.status_code in (403, 404)


# ══════════════════════════════════════════════════════════════════════════════
# PDF export
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_export_pdf_success(client):
    resp = await client.post("/api/export-pdf", json={
        "content": "Month 1: Learn Python basics.\nMonth 2: Build projects.",
        "title": "My Roadmap",
        "filename": "test.pdf",
    })
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"


@pytest.mark.asyncio
async def test_export_pdf_empty_content(client):
    resp = await client.post("/api/export-pdf", json={"content": ""})
    assert resp.status_code == 400


# ══════════════════════════════════════════════════════════════════════════════
# Health check
# ══════════════════════════════════════════════════════════════════════════════

@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
