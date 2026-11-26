"""Sync DB session for Celery worker tasks.

Celery's prefork worker model doesn't play nicely with asyncio engines, so the
worker uses a parallel sync engine derived from the same DATABASE_URL.
"""
from __future__ import annotations

from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .config import settings


def _to_sync_url(url: str) -> str:
    # SQLite async driver -> default sync sqlite
    url = url.replace("+aiosqlite", "")
    # Postgres async driver -> psycopg2 (most widely available sync driver)
    url = url.replace("+asyncpg", "+psycopg2")
    return url


sync_engine = create_engine(
    _to_sync_url(settings.database_url),
    future=True,
    pool_pre_ping=True,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
)

SyncSessionLocal = sessionmaker(sync_engine, expire_on_commit=False, class_=Session)


@contextmanager
def get_sync_db():
    db = SyncSessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
