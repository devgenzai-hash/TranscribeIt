"""API key management — JWT-only (web users only can mint API keys)."""
from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..auth.dependencies import CurrentUserJWT
from ..auth.utils import generate_api_key
from ..database import get_db
from ..db_models import APIKey
from .schemas import APIKeyCreateRequest, APIKeyCreateResponse, APIKeyOut

router = APIRouter(prefix="/api/v1/keys", tags=["api-keys"])


@router.get("", response_model=list[APIKeyOut])
async def list_keys(
    user: CurrentUserJWT, db: Annotated[AsyncSession, Depends(get_db)]
) -> list[APIKey]:
    stmt = (
        select(APIKey)
        .where(APIKey.user_id == user.id)
        .order_by(APIKey.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())


@router.post("", response_model=APIKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_key(
    body: APIKeyCreateRequest,
    user: CurrentUserJWT,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> APIKeyCreateResponse:
    full, prefix, hashed = generate_api_key()
    key = APIKey(
        user_id=user.id,
        key_prefix=prefix,
        key_hash=hashed,
        name=body.name.strip(),
    )
    db.add(key)
    await db.commit()
    await db.refresh(key)
    return APIKeyCreateResponse.model_validate(key).model_copy(update={"key": full})


@router.delete("/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_key(
    key_id: uuid.UUID,
    user: CurrentUserJWT,
    db: Annotated[AsyncSession, Depends(get_db)],
) -> None:
    key = await db.get(APIKey, key_id)
    if key is None or key.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Key not found")
    key.is_active = False
    await db.commit()
