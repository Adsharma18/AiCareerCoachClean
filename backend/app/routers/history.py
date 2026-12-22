"""
History Router — lets authenticated users retrieve their own debate history.

GET /api/history           — all sessions for the current user
GET /api/history/{session} — full transcript for one session
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, distinct
from typing import List
from datetime import datetime
from pydantic import BaseModel

from ..dependencies import get_db, get_current_user
from ..models import ChatHistory, User

router = APIRouter(prefix="/api/history", tags=["history"])


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    timestamp: datetime

    class Config:
        from_attributes = True


class SessionSummary(BaseModel):
    session_id: str
    message_count: int
    last_active: datetime


@router.get("", response_model=List[SessionSummary])
async def list_sessions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Return a summary of all chat sessions belonging to the authenticated user."""
    result = await db.execute(
        select(ChatHistory)
        .where(ChatHistory.user_id == current_user.id)
        .order_by(ChatHistory.timestamp.desc())
    )
    records = result.scalars().all()

    # Group by session_id
    sessions: dict = {}
    for r in records:
        if r.session_id not in sessions:
            sessions[r.session_id] = {"count": 0, "last": r.timestamp}
        sessions[r.session_id]["count"] += 1
        if r.timestamp > sessions[r.session_id]["last"]:
            sessions[r.session_id]["last"] = r.timestamp

    return [
        SessionSummary(
            session_id=sid,
            message_count=data["count"],
            last_active=data["last"],
        )
        for sid, data in sessions.items()
    ]


@router.get("/{session_id}", response_model=List[MessageOut])
async def get_session_history(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Return the full transcript for one session.

    Returns HTTP 403 if the session belongs to another user.
    Returns HTTP 404 if the session does not exist.
    """
    result = await db.execute(
        select(ChatHistory)
        .where(
            ChatHistory.session_id == session_id,
            ChatHistory.user_id == current_user.id,
        )
        .order_by(ChatHistory.timestamp.asc())
    )
    messages = result.scalars().all()

    if not messages:
        # Check whether the session exists at all (to distinguish 404 vs 403)
        any_result = await db.execute(
            select(ChatHistory).where(ChatHistory.session_id == session_id).limit(1)
        )
        if any_result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have access to this session.",
            )
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )

    return messages
