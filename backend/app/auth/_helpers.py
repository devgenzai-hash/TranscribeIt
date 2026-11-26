"""Small helpers split out to avoid cyclic imports."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from ..db_models import APIKey


async def update_api_key_last_used(db: AsyncSession, key: APIKey) -> None:
    key.last_used_at = datetime.now(timezone.utc)
    await db.commit()
