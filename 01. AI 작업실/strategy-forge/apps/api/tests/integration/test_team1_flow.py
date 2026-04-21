"""End-to-end Team 1 flow through the HTTP API (mock mode)."""
from __future__ import annotations

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient


@pytest.mark.asyncio
@pytest.mark.integration
async def test_full_team1_flow(
    app_with_db: Any, sample_idea_payload: dict[str, Any]
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
    ) as client:
        # 1. Create session
        r = await client.post("/sessions", json={"locale": "ko"})
        assert r.status_code == 200, r.text
        body = r.json()
        session_id = body["session_id"]
        assert body["state"] == "initiated"

        # 2. Submit initial idea (attempt=1 → need_more_info)
        r = await client.post(
            f"/sessions/{session_id}/idea", json=sample_idea_payload
        )
        assert r.status_code == 200, r.text
        detail = r.json()
        assert detail["state"] == "team1_awaiting_user"
        assert detail["team1"]["status"] == "need_more_info"
        assert len(detail["team1"]["questions"]) >= 3
        assert detail["total_input_tokens"] > 0

        # 3. Submit answers (attempt=2 → complete)
        r = await client.post(
            f"/sessions/{session_id}/answers",
            json={"answers": {"q1": "교사 B2B", "q2": "월 구독 9,900원"}},
        )
        assert r.status_code == 200, r.text
        detail = r.json()
        assert detail["state"] == "team1_complete"
        assert detail["team1"]["status"] == "complete"
        assert detail["team1"]["idea_spec"] is not None
        assert detail["team1"]["idea_spec"]["target"]
        assert len(detail["outputs"]) == 2  # two agent runs recorded


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cookie_isolation(app_with_db: Any) -> None:
    """A session created by one anon user cannot be read by another."""
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
    ) as client_a:
        r = await client_a.post("/sessions", json={"locale": "ko"})
        session_id = r.json()["session_id"]

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
    ) as client_b:
        r = await client_b.get(f"/sessions/{session_id}")
        assert r.status_code in (401, 403)


@pytest.mark.asyncio
@pytest.mark.integration
async def test_wrong_state_rejects_answers(
    app_with_db: Any, sample_idea_payload: dict[str, Any]
) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
    ) as client:
        r = await client.post("/sessions", json={"locale": "ko"})
        session_id = r.json()["session_id"]

        # Submitting answers in state=initiated must fail.
        r = await client.post(
            f"/sessions/{session_id}/answers",
            json={"answers": {"q": "early"}},
        )
        assert r.status_code == 409
