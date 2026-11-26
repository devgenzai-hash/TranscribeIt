"""FastAPI dependencies for auth: JWT bearer and API key."""
from __future__ import annotations

import uuid
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..db_models import APIKey, User
from ._helpers import update_api_key_last_used
from .utils import decode_token, verify_api_key

_bearer = HTTPBearer(auto_error=False)


async def _load_user(db: AsyncSession, user_id: str) -> User:
    try:
        uid = uuid.UUID(user_id)
    except (TypeError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")
    user = await db.get(User, uid)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user


async def get_current_user_jwt(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
    except jwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return await _load_user(db, payload["sub"])


async def get_current_user_api_key(
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> User:
    if not x_api_key:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Missing API key")
    prefix = x_api_key[:12] if len(x_api_key) >= 12 else x_api_key
    stmt = select(APIKey).where(APIKey.key_prefix == prefix, APIKey.is_active.is_(True))
    result = await db.execute(stmt)
    candidates = result.scalars().all()
    matched: APIKey | None = next(
        (k for k in candidates if verify_api_key(x_api_key, k.key_hash)), None
    )
    if matched is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid API key")
    user = await db.get(User, matched.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="User inactive")
    await update_api_key_last_used(db, matched)
    return user


async def get_current_user(
    db: Annotated[AsyncSession, Depends(get_db)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)] = None,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> User:
    """Accept either a JWT bearer token OR an X-API-Key header."""
    if x_api_key:
        return await get_current_user_api_key(x_api_key, db)
    if credentials:
        return await get_current_user_jwt(credentials, db)
    raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Authentication required")


CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentUserJWT = Annotated[User, Depends(get_current_user_jwt)]
