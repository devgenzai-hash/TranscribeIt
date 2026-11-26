"""Quota checks and updates. Sync helpers are for the Celery worker; async for the API."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import Session

from ..config import settings
from ..db_models import UsageRecord, User


@dataclass
class QuotaSnapshot:
    transcriptions_used: int
    transcriptions_limit: int
    minutes_used: float
    minutes_limit: float

    @property
    def exceeded(self) -> bool:
        return (
            self.transcriptions_used >= self.transcriptions_limit
            or self.minutes_used >= self.minutes_limit
        )


def quota_for(user: User) -> QuotaSnapshot:
    return QuotaSnapshot(
        transcriptions_used=user.transcription_count,
        transcriptions_limit=settings.free_tier_max_transcriptions,
        minutes_used=float(user.total_minutes_used),
        minutes_limit=settings.free_tier_max_minutes,
    )


def check_quota(user: User) -> tuple[bool, str | None]:
    q = quota_for(user)
    if q.transcriptions_used >= q.transcriptions_limit:
        return False, "Transcription count limit reached for free tier"
    if q.minutes_used >= q.minutes_limit:
        return False, "Audio minutes limit reached for free tier"
    return True, None


async def check_quota_async(db: AsyncSession, user: User) -> tuple[bool, str | None]:
    await db.refresh(user)
    return check_quota(user)


def record_usage_sync(
    db: Session, user: User, job_id, minutes_used: float, source: str
) -> None:
    user.transcription_count = (user.transcription_count or 0) + 1
    user.total_minutes_used = float(user.total_minutes_used or 0.0) + max(0.0, minutes_used)
    db.add(
        UsageRecord(
            user_id=user.id,
            job_id=job_id,
            minutes_used=max(0.0, minutes_used),
            source=source,
        )
    )
    db.add(user)


def would_exceed_after(user: User, additional_minutes: float) -> tuple[bool, str | None]:
    q = quota_for(user)
    if q.minutes_used + additional_minutes > q.minutes_limit:
        return True, "This media would exceed your remaining minutes quota"
    return False, None


def now_utc() -> datetime:
    return datetime.now(timezone.utc)
