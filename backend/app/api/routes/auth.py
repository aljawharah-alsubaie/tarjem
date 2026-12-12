from __future__ import annotations

import uuid

from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app.api.deps import AppSettings, CurrentUser, DbSession
from app.core.security import (
    create_access_token,
    generate_api_key,
    hash_api_key,
    hash_password,
    verify_password,
)
from app.db.base import utcnow
from app.models import ApiKey, User
from app.schemas import (
    ApiKeyCreate,
    ApiKeyCreated,
    ApiKeyOut,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UserOut,
)
from app.services.rate_limit import get_rate_limiter

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

LOGIN_ATTEMPTS_PER_MINUTE = 10


def _limit_by_ip(request: Request, action: str) -> None:
    """Slow down password guessing: few attempts per minute per IP address."""
    client = request.client.host if request.client else "unknown"
    result = get_rate_limiter().hit(f"{action}:{client}", LOGIN_ATTEMPTS_PER_MINUTE, 60)
    if not result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many attempts, try again later",
            headers={"Retry-After": str(result.reset_in_seconds)},
        )


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: DbSession, settings: AppSettings):
    _limit_by_ip(request, "register")
    email = payload.email.lower()
    if db.scalar(select(User).where(User.email == email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")
    user = User(
        email=email,
        password_hash=hash_password(payload.password, settings.password_iterations),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: DbSession, settings: AppSettings):
    _limit_by_ip(request, "login")
    user = db.scalar(select(User).where(User.email == payload.email.lower()))
    # Same message for "no such user" and "wrong password": do not reveal which emails exist.
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Wrong email or password"
        )
    token = create_access_token(str(user.id), settings.secret_key, settings.access_token_minutes)
    return TokenResponse(access_token=token, expires_in_minutes=settings.access_token_minutes)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser):
    return user


@router.get("/api-keys", response_model=list[ApiKeyOut])
def list_api_keys(user: CurrentUser, db: DbSession):
    return db.scalars(
        select(ApiKey).where(ApiKey.owner_id == user.id).order_by(ApiKey.created_at.desc())
    ).all()


@router.post("/api-keys", response_model=ApiKeyCreated, status_code=status.HTTP_201_CREATED)
def create_api_key(payload: ApiKeyCreate, user: CurrentUser, db: DbSession):
    plain = generate_api_key()
    api_key = ApiKey(
        owner_id=user.id, name=payload.name, key_hash=hash_api_key(plain), prefix=plain[:12]
    )
    db.add(api_key)
    db.commit()
    db.refresh(api_key)
    return ApiKeyCreated.model_validate(
        {**ApiKeyOut.model_validate(api_key).model_dump(), "key": plain}
    )


@router.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_api_key(key_id: uuid.UUID, user: CurrentUser, db: DbSession):
    api_key = db.get(ApiKey, key_id)
    if api_key is None or api_key.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="API key not found")
    api_key.revoked_at = utcnow()
    db.commit()
