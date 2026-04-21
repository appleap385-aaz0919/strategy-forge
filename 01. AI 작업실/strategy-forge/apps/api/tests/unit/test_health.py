"""Phase 0 smoke test: /health endpoint returns ok."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from strategy_forge.main import app


@pytest.mark.asyncio
@pytest.mark.unit
async def test_health_ok() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["app"] == "StrategyForge"
    assert "version" in body


@pytest.mark.asyncio
@pytest.mark.unit
async def test_root_ok() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert "StrategyForge" in response.json()["message"]
