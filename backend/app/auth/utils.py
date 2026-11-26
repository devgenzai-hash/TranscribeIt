"""Auth utilities: password hashing, JWT creation/verification, API key gen/hash."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from passlib.context import CryptContext

from ..config import settings

# bcrypt has a 72-byte input limit; passlib handles errors clearly.
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

API_KEY_PREFIX = "sk_live_"


# ---- Passwords ----------------------------------------------------------


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except ValueError:
        return False


# ---- JWT ----------------------------------------------------------------


def _create_token(subject: str, expires_delta: timedelta, token_type: str) -> str:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": subject,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
        "type": token_type,
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_access_token(user_id: uuid.UUID | str) -> str:
    return _create_token(
        str(user_id),
        timedelta(minutes=settings.access_token_expire_minutes),
        "access",
    )


def create_refresh_token(user_id: uuid.UUID | str) -> str:
    return _create_token(
        str(user_id),
        timedelta(days=settings.refresh_token_expire_days),
        "refresh",
    )


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    """Decode and validate a JWT. Raises `jwt.PyJWTError` subclasses on failure."""
    payload = jwt.decode(
        token,
        settings.secret_key,
        algorithms=[settings.jwt_algorithm],
        options={"require": ["exp", "sub", "type"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError(f"Expected {expected_type} token")
    return payload


# ---- API keys -----------------------------------------------------------


def generate_api_key() -> tuple[str, str, str]:
    """Generate a new API key.

    Returns: (full_key, prefix_for_display, hash_for_storage)
    """
    raw = secrets.token_urlsafe(32)
    full = f"{API_KEY_PREFIX}{raw}"
    prefix = full[: len(API_KEY_PREFIX) + 4]
    return full, prefix, hash_api_key(full)


def hash_api_key(key: str) -> str:
    """Deterministic HMAC-SHA256 of the API key (with secret_key) for lookup."""
    return hmac.new(
        settings.secret_key.encode("utf-8"), key.encode("utf-8"), hashlib.sha256
    ).hexdigest()


def verify_api_key(plain: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_api_key(plain), stored_hash)
