"""Phase 1 smoke: Hello agent returns a non-empty response in mock mode."""
from __future__ import annotations

import pytest
from httpx import ASGITransport, AsyncClient

from strategy_forge.agents.base import AgentInput
from strategy_forge.agents.hello import HelloAgent
from strategy_forge.main import app


@pytest.mark.asyncio
@pytest.mark.unit
async def test_hello_agent_mock_mode() -> None:
    agent = HelloAgent()
    out = await agent.run(AgentInput(user_message="상태 확인", locale="ko"))
    assert out.agent == "Hello"
    assert out.content  # fixture provides text
    assert out.usage.input_tokens > 0
    assert out.usage.output_tokens > 0
    assert out.usage.cost_usd >= 0


@pytest.mark.asyncio
@pytest.mark.unit
async def test_hello_route() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/hello", json={"message": "ping", "locale": "ko"})
    assert response.status_code == 200
    body = response.json()
    assert body["agent"] == "Hello"
    assert len(body["content"]) > 0
    assert body["model"].startswith("claude-")


@pytest.mark.asyncio
@pytest.mark.unit
async def test_hello_route_english() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/hello", json={"message": "ping", "locale": "en"})
    assert response.status_code == 200
