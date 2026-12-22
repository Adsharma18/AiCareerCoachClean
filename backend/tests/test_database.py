"""
Database tests — verify that ORM models, relationships, and constraints work correctly.
"""

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.models import User, ChatHistory
from app.services.auth_service import hash_password


@pytest.mark.asyncio
async def test_user_created_correctly(db_session):
    user = User(
        name="Test User",
        email="test@example.com",
        hashed_password=hash_password("StrongPass1"),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    assert user.id is not None
    assert user.email == "test@example.com"
    assert user.created_at is not None


@pytest.mark.asyncio
async def test_password_is_stored_hashed(db_session):
    plain = "StrongPass1"
    user = User(
        name="Hash Test",
        email="hash@example.com",
        hashed_password=hash_password(plain),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    # The stored value must NOT be the plain-text password
    assert user.hashed_password != plain
    # Must be a bcrypt hash
    assert user.hashed_password.startswith("$2")


@pytest.mark.asyncio
async def test_duplicate_email_raises(db_session):
    u1 = User(name="A", email="dup@example.com", hashed_password="x")
    u2 = User(name="B", email="dup@example.com", hashed_password="y")
    db_session.add(u1)
    await db_session.commit()
    db_session.add(u2)
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


@pytest.mark.asyncio
async def test_chat_history_linked_to_user(db_session):
    user = User(
        name="Chat User",
        email="chatuser@example.com",
        hashed_password=hash_password("StrongPass1"),
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)

    msg = ChatHistory(
        session_id="session-001",
        role="user",
        content="Hello coach",
        user_id=user.id,
    )
    db_session.add(msg)
    await db_session.commit()
    await db_session.refresh(msg)

    assert msg.user_id == user.id
    assert msg.id is not None


@pytest.mark.asyncio
async def test_chat_history_anonymous_allowed(db_session):
    """user_id is nullable — anonymous sessions must work."""
    msg = ChatHistory(
        session_id="anon-session",
        role="user",
        content="Anonymous message",
        user_id=None,
    )
    db_session.add(msg)
    await db_session.commit()
    await db_session.refresh(msg)
    assert msg.user_id is None
    assert msg.id is not None


@pytest.mark.asyncio
async def test_query_user_by_email(db_session):
    user = User(
        name="Query User",
        email="query@example.com",
        hashed_password=hash_password("StrongPass1"),
    )
    db_session.add(user)
    await db_session.commit()

    result = await db_session.execute(
        select(User).where(User.email == "query@example.com")
    )
    found = result.scalar_one_or_none()
    assert found is not None
    assert found.name == "Query User"


@pytest.mark.asyncio
async def test_chat_history_isolation_by_user(db_session):
    """Two users with the same session_id see only their own messages."""
    u1 = User(name="U1", email="u1@example.com", hashed_password="x")
    u2 = User(name="U2", email="u2@example.com", hashed_password="y")
    db_session.add_all([u1, u2])
    await db_session.commit()
    await db_session.refresh(u1)
    await db_session.refresh(u2)

    db_session.add(ChatHistory(session_id="shared", role="user", content="U1 msg", user_id=u1.id))
    db_session.add(ChatHistory(session_id="shared", role="user", content="U2 msg", user_id=u2.id))
    await db_session.commit()

    r1 = await db_session.execute(
        select(ChatHistory).where(ChatHistory.session_id == "shared", ChatHistory.user_id == u1.id)
    )
    r2 = await db_session.execute(
        select(ChatHistory).where(ChatHistory.session_id == "shared", ChatHistory.user_id == u2.id)
    )
    u1_msgs = r1.scalars().all()
    u2_msgs = r2.scalars().all()

    assert len(u1_msgs) == 1
    assert u1_msgs[0].content == "U1 msg"
    assert len(u2_msgs) == 1
    assert u2_msgs[0].content == "U2 msg"
