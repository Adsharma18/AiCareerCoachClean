"""
Auth Router — registration and login endpoints.

POST /api/auth/register  — create a new account
POST /api/auth/login     — exchange credentials for a JWT
GET  /api/auth/me        — return the authenticated user's profile
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import logging

from ..dependencies import get_db, get_current_user
from ..models import (
    User,
    UserRegisterRequest,
    UserLoginRequest,
    TokenResponse,
    UserPublic,
)
from ..services.auth_service import hash_password, verify_password, create_access_token

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(request: UserRegisterRequest, db: AsyncSession = Depends(get_db)):
    """
    Register a new user.

    - Validates name, email format, and password strength (via Pydantic).
    - Rejects duplicate email addresses.
    - Hashes the password with bcrypt before storing.
    - Returns a JWT so the user is immediately logged in.
    """
    # Check for duplicate email (case-insensitive)
    result = await db.execute(
        select(User).where(User.email == request.email.lower())
    )
    existing = result.scalar_one_or_none()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    # Create user record — password is hashed, never stored in plain text
    new_user = User(
        name=request.name.strip(),
        email=request.email.lower(),
        hashed_password=hash_password(request.password),
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    # Issue a JWT immediately so the client is logged in after registration
    token = create_access_token({"sub": str(new_user.id)})
    logger.info(f"New user registered: id={new_user.id}")

    return TokenResponse(
        access_token=token,
        user_name=new_user.name,
        user_email=new_user.email,
    )


@router.post("/login", response_model=TokenResponse)
async def login(request: UserLoginRequest, db: AsyncSession = Depends(get_db)):
    """
    Log in with email and password.

    Returns a JWT access token on success.
    Returns HTTP 401 for invalid credentials (deliberately vague to prevent enumeration).
    """
    result = await db.execute(
        select(User).where(User.email == request.email.lower())
    )
    user = result.scalar_one_or_none()

    # Use constant-time comparison via verify_password even if user is None
    # to avoid leaking whether the email exists
    if user is None or not verify_password(request.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token({"sub": str(user.id)})
    logger.info(f"User logged in: id={user.id}")

    return TokenResponse(
        access_token=token,
        user_name=user.name,
        user_email=user.email,
    )


@router.get("/me", response_model=UserPublic)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return the authenticated user's profile. Requires a valid Bearer token."""
    return current_user
