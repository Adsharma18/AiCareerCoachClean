"""
Test configuration — sets up an isolated in-memory SQLite database for every test run.

Key design decisions:
- Uses a separate in-memory SQLite URL so tests never touch career.db.
- Patches settings before any app code imports the real database.
- Each test function gets a fresh DB session via the override.
"""

import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

# ── Override settings BEFORE importing the app ────────────────────────────────
import os
os.environ["GROQ_API_KEY"] = "test-groq-key-not-real"
os.environ["JWT_SECRET_KEY"] = "test-jwt-secret-for-testing-only"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"

from app.main import app
from app.database import Base
from app.dependencies import get_db

# ── In-memory test engine ─────────────────────────────────────────────────────
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest_asyncio.fixture(scope="function")
async def db_session():
    """Create all tables, yield a session, then drop all tables."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with TestSessionLocal() as session:
        yield session
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def client(db_session):
    """
    Yield an AsyncClient wired to the FastAPI app with the test DB injected.
    """
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


# ── Shared helpers ────────────────────────────────────────────────────────────

VALID_USER = {
    "name": "Test User",
    "email": "test@example.com",
    "password": "SecurePass1",
}


async def register_and_login(client) -> str:
    """Register a user and return the JWT access token."""
    resp = await client.post("/api/auth/register", json=VALID_USER)
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]
