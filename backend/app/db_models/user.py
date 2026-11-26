from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Float, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from ..database import Base
from ._types import GUID, SHORT_STR, TIMESTAMP, utcnow


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(GUID(), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(SHORT_STR, unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), default="free", nullable=False)
    transcription_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_minutes_used: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    stripe_customer_id: Mapped[str | None] = mapped_column(SHORT_STR, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, default=utcnow, nullable=False)
