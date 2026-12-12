"""Reusable dependencies injected into route functions by FastAPI.

`Depends(...)` lets each route declare what it needs (a DB session, the
current user) and FastAPI provides it. This keeps routes short and makes
testing easy: tests can override any dependency.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import API_KEY_PREFIX, decode_access_token, hash_api_key
from app.db.base import utcnow
from app.db.session import get_sessionmaker
from app.models import ApiKey, User
from app.services.rate_limit import get_rate_limiter


def get_db() -> Iterator[Session]:
    session = get_sessionmaker()()
    try:
        yield session
    finally:
        session.close()


DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]

UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Not authenticated",
    headers={"WWW-Authenticate": "Bearer"},
)


def get_current_user(
    db: DbSession,
    settings: AppSettings,
    authorization: Annotated[str | None, Header()] = None,
    x_api_key: Annotated[str | None, Header()] = None,
) -> User:
    """Accept either `Authorization: Bearer <jwt>` or `X-API-Key: trj_...`."""
    if x_api_key:
        if not x_api_key.startswith(API_KEY_PREFIX):
            raise UNAUTHORIZED
        api_key = db.scalar(
            select(ApiKey).where(
                ApiKey.key_hash == hash_api_key(x_api_key), ApiKey.revoked_at.is_(None)
            )
        )
        if api_key is None:
            raise UNAUTHORIZED
        api_key.last_used_at = utcnow()
        db.commit()
        return api_key.owner

    if authorization and authorization.lower().startswith("bearer "):
        user_id = decode_access_token(authorization.split(" ", 1)[1], settings.secret_key)
        if user_id:
            try:
                user = db.get(User, uuid.UUID(user_id))
            except ValueError:
                user = None
            if user is not None:
                return user

    raise UNAUTHORIZED


CurrentUser = Annotated[User, Depends(get_current_user)]


def rate_limit(request: Request, response: Response, user: CurrentUser, settings: AppSettings):
    result = get_rate_limiter().hit(f"user:{user.id}", settings.rate_limit_per_minute, 60)
    response.headers["X-RateLimit-Limit"] = str(settings.rate_limit_per_minute)
    response.headers["X-RateLimit-Remaining"] = str(result.remaining)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many requests, slow down",
            headers={"Retry-After": str(result.reset_in_seconds)},
        )
    return user


RateLimitedUser = Annotated[User, Depends(rate_limit)]
