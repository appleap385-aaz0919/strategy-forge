"""Shared pytest fixtures.

Environment is pinned BEFORE any ``strategy_forge`` modules are imported so
that the module-level async engine uses the in-memory SQLite URL.
"""
from __future__ import annotations

import os
from collections.abc import AsyncIterator
from typing import Any

import pytest
import pytest_asyncio

# Must be set before any strategy_forge import below.
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///:memory:")
os.environ.setdefault("LLM_MOCK", "true")
os.environ.setdefault("STORAGE_BACKEND", "local")
os.environ.setdefault("STORAGE_LOCAL_PATH", "./storage/artifacts")

from strategy_forge.config import get_settings  # noqa: E402

get_settings.cache_clear()

from strategy_forge.db.base import Base  # noqa: E402
from strategy_forge.db.session import engine  # noqa: E402
from strategy_forge.main import app as fastapi_app  # noqa: E402


@pytest_asyncio.fixture
async def app_with_db() -> AsyncIterator[Any]:
    """Reset the schema per test so integration tests do not leak state."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    yield fastapi_app


@pytest.fixture
def sample_idea_payload() -> dict[str, Any]:
    return {
        "idea": {
            "one_liner": "교과서 기반 AI 문항 생성·시험지·자동채점 B2B 교육 SaaS",
            "problem": "교사의 문항 제작·채점 시간 부담이 큼",
            "solution": "교과서 단원 → 성취기준 매핑 → AI 문항 생성 → 시험지 → 자동채점",
        }
    }
