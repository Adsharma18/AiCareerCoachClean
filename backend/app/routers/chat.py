"""
Chat Router — handles chat with optional user association.

Authenticated requests (Bearer token present) associate messages with the user.
Unauthenticated requests fall back to anonymous session_id-based history.
"""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from langdetect import detect, LangDetectException
from datetime import datetime
from typing import Optional
import logging

from ..dependencies import get_db
from ..models import ChatRequest, ChatResponse, ChatHistory, User
from ..services.llm_service import generate_llm_response
from ..services.auth_service import decode_access_token

router = APIRouter()
logger = logging.getLogger(__name__)

# Optional scheme — does NOT auto-reject unauthenticated requests
_optional_oauth2 = OAuth2PasswordBearer(tokenUrl="/api/auth/login", auto_error=False)


async def _get_optional_user(
    token: Optional[str] = Depends(_optional_oauth2),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """Return the authenticated User if a valid token is provided, else None."""
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload:
        return None
    user_id = payload.get("sub")
    if not user_id:
        return None
    result = await db.execute(select(User).where(User.id == int(user_id)))
    return result.scalar_one_or_none()


@router.post("/chat", response_model=ChatResponse)
async def chat_with_coach(
    request: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: Optional[User] = Depends(_get_optional_user),
):
    """
    Main chat endpoint.

    - Works for both authenticated and anonymous users.
    - When authenticated, messages are linked to the user's account.
    - History is scoped to (session_id, user_id) for authenticated users,
      or just session_id for anonymous users.
    """
    if not request.message or not request.message.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty.")
    if len(request.message) > 4000:
        raise HTTPException(status_code=400, detail="Message is too long (max 4000 characters).")
    if not request.session_id or not request.session_id.strip():
        raise HTTPException(status_code=400, detail="Session ID is required.")

    try:
        # 1. Language detection
        is_hindi = False
        try:
            detected = detect(request.message)
            is_hindi = detected == "hi"
        except LangDetectException:
            pass

        # 2. Fetch history scoped to this user (or session for anon)
        query = select(ChatHistory).where(
            ChatHistory.session_id == request.session_id
        )
        if current_user:
            query = query.where(ChatHistory.user_id == current_user.id)
        else:
            query = query.where(ChatHistory.user_id == None)

        result = await db.execute(query.order_by(ChatHistory.timestamp.asc()))
        history_records = result.scalars().all()

        history_messages = [
            {"role": h.role, "content": h.content}
            for h in history_records
        ]
        if len(history_messages) > 20:
            history_messages = history_messages[-20:]

        # 3. Generate AI response
        ai_reply = await generate_llm_response(
            user_message=request.message,
            history=history_messages,
            is_hindi=is_hindi,
        )

        # 4. Persist both messages
        now = datetime.utcnow()
        user_id = current_user.id if current_user else None

        db.add(ChatHistory(
            session_id=request.session_id,
            role="user",
            content=request.message,
            timestamp=now,
            user_id=user_id,
        ))
        db.add(ChatHistory(
            session_id=request.session_id,
            role="assistant",
            content=ai_reply,
            timestamp=now,
            user_id=user_id,
        ))
        await db.commit()

        return ChatResponse(reply=ai_reply)

    except HTTPException:
        await db.rollback()
        raise
    except Exception:
        await db.rollback()
        logger.exception("Error in chat endpoint")
        raise HTTPException(
            status_code=500,
            detail="An error occurred while processing your request. Please try again.",
        )
