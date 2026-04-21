"""Phase 7 tests: cost limit, session delete, recovery, cost breakdown."""
from __future__ import annotations

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import Session
from strategy_forge.orchestrator.cost_guard import (
    CostLimitExceeded,
    ensure_within_budget,
)
from strategy_forge.state import SessionState


# ---------------------------------------------------------------------------
# Cost limit enforcement
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cost_guard_allows_within_budget(app_with_db: Any) -> None:
    async with sessionmaker() as db:
        s = Session(
            anon_user_id="a",
            locale="ko",
            state=SessionState.INITIATED.value,
            total_cost_usd=0.5,
        )
        db.add(s)
        await db.flush()
        # Must not raise; total_cost_usd (0.5) << limit (30)
        await ensure_within_budget(db, s)
        await db.rollback()


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cost_guard_aborts_when_over_limit(app_with_db: Any) -> None:
    async with sessionmaker() as db:
        s = Session(
            anon_user_id="a",
            locale="ko",
            state=SessionState.TEAM2_ANALYSIS.value,
            total_cost_usd=35.0,  # above the $30 default limit
        )
        db.add(s)
        await db.flush()

        with pytest.raises(CostLimitExceeded):
            await ensure_within_budget(db, s)

        # State must be transitioned to ABORTED.
        assert s.state == SessionState.ABORTED.value
        await db.commit()


# ---------------------------------------------------------------------------
# Session delete
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_delete_session_removes_from_db(app_with_db: Any) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db), base_url="http://test"
    ) as client:
        r = await client.post("/sessions", json={"locale": "ko"})
        session_id = r.json()["session_id"]

        r = await client.delete(f"/sessions/{session_id}")
        assert r.status_code == 204

        # Subsequent GET must 404 (session row is gone).
        r = await client.get(f"/sessions/{session_id}")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# Cost dashboard endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cost_summary_endpoint(app_with_db: Any) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db), base_url="http://test"
    ) as client:
        r = await client.post("/sessions", json={"locale": "ko"})
        session_id = r.json()["session_id"]

        r = await client.post(
            f"/sessions/{session_id}/idea",
            json={"idea": {"one_liner": "AI 문항"}},
        )
        r = await client.post(
            f"/sessions/{session_id}/answers",
            json={"answers": {"q1": "교사"}},
        )

        r = await client.get(f"/sessions/{session_id}/cost")
        assert r.status_code == 200
        body = r.json()
        assert body["total_cost_usd"] > 0
        assert body["limit_usd"] == 30.0
        assert body["usage_pct"] >= 0
        assert len(body["by_agent"]) >= 1
        # Team1_Intake should appear in the breakdown.
        assert any(a["agent_name"] == "Team1_Intake" for a in body["by_agent"])


# ---------------------------------------------------------------------------
# Recovery endpoint
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_recover_rejects_non_aborted(app_with_db: Any) -> None:
    async with AsyncClient(
        transport=ASGITransport(app=app_with_db), base_url="http://test"
    ) as client:
        r = await client.post("/sessions", json={"locale": "ko"})
        session_id = r.json()["session_id"]

        r = await client.post(
            f"/sessions/{session_id}/recover",
            json={"action": "restart"},
        )
        assert r.status_code == 409


@pytest.mark.asyncio
@pytest.mark.integration
async def test_recover_restart_returns_to_last_completed_phase(
    app_with_db: Any,
) -> None:
    """H-P7-2: restart must read session_events and return to the latest
    ``*_COMPLETE`` state, NOT always TEAM1_COMPLETE."""
    from strategy_forge.models.session import SessionEvent

    async with sessionmaker() as db:
        s = Session(
            anon_user_id="test-anon",
            locale="ko",
            state=SessionState.ABORTED.value,
        )
        db.add(s)
        await db.flush()
        # Simulate a session that reached TEAM3_COMPLETE before aborting
        # during Team 4. Order matters — last insert wins for reverse scan.
        for to_state in (
            SessionState.TEAM1_COMPLETE.value,
            SessionState.TEAM2_COMPLETE.value,
            SessionState.TEAM3_COMPLETE.value,
        ):
            db.add(
                SessionEvent(
                    session_id=s.id,
                    event_type="state_changed",
                    payload={"from": "x", "to": to_state},
                )
            )
        await db.commit()
        session_id = s.id

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        cookies={"sf_anon_id": "test-anon"},
    ) as client:
        r = await client.post(
            f"/sessions/{session_id}/recover",
            json={"action": "restart"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["state"] == SessionState.TEAM3_COMPLETE.value


@pytest.mark.asyncio
@pytest.mark.integration
async def test_recover_restart_without_history_returns_422(
    app_with_db: Any,
) -> None:
    """If no prior *_COMPLETE event exists, restart must not silently drop
    the user at TEAM1_COMPLETE — it should 422 so the UI offers redesign."""
    async with sessionmaker() as db:
        s = Session(
            anon_user_id="test-anon",
            locale="ko",
            state=SessionState.ABORTED.value,
        )
        db.add(s)
        await db.commit()
        session_id = s.id

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        cookies={"sf_anon_id": "test-anon"},
    ) as client:
        r = await client.post(
            f"/sessions/{session_id}/recover",
            json={"action": "restart"},
        )
        assert r.status_code == 422


@pytest.mark.asyncio
@pytest.mark.integration
async def test_recover_redesign_sends_to_awaiting_user(
    app_with_db: Any,
) -> None:
    async with sessionmaker() as db:
        s = Session(
            anon_user_id="test-anon",
            locale="ko",
            state=SessionState.ABORTED.value,
        )
        db.add(s)
        await db.commit()
        session_id = s.id

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        cookies={"sf_anon_id": "test-anon"},
    ) as client:
        r = await client.post(
            f"/sessions/{session_id}/recover",
            json={"action": "redesign"},
        )
        assert r.status_code == 200, r.text
        assert r.json()["state"] == SessionState.TEAM1_AWAITING_USER.value
