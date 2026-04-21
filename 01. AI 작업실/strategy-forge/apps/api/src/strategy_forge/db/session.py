"""Async SQLAlchemy engine and session factory.

For Phase 2 we use ``Base.metadata.create_all`` at startup — Alembic
migrations are introduced later when the schema becomes more volatile.
"""
from __future__ import annotations

import os
from collections.abc import AsyncIterator
from pathlib import Path

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import StaticPool

from strategy_forge.config import get_settings
from strategy_forge.db.base import Base

_settings = get_settings()


def _ensure_sqlite_dir(url: str) -> None:
    """Create the parent directory for SQLite URLs if needed."""
    prefix = "sqlite+aiosqlite:///"
    if not url.startswith(prefix):
        return
    file_part = url[len(prefix) :]
    if ":memory:" in file_part or not file_part:
        return
    if file_part.startswith("/"):  # absolute path
        path = Path(file_part)
    else:
        path = Path(os.getcwd()) / file_part
    path.parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(_settings.database_url)

_is_memory = ":memory:" in _settings.database_url

# In-memory SQLite: share a single connection across all async sessions,
# otherwise each connection gets an isolated DB and tables vanish.
engine_kwargs: dict[str, object] = {"echo": False, "future": True}
if _is_memory:
    engine_kwargs["poolclass"] = StaticPool
    engine_kwargs["connect_args"] = {"check_same_thread": False}

engine = create_async_engine(_settings.database_url, **engine_kwargs)

sessionmaker = async_sessionmaker(
    engine,
    expire_on_commit=False,
    class_=AsyncSession,
)


async def get_session() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency that yields an async session."""
    async with sessionmaker() as session:
        yield session


async def create_all() -> None:
    """Create all tables (used on startup in lieu of Alembic for Phase 2)."""
    # Import models so metadata is populated.
    from strategy_forge import models  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
