"""End-to-end Team 2 pipeline: reject → rework → pass (mock mode)."""
from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import AgentOutput, Session, SessionEvent, Validation
from strategy_forge.orchestrator.runner import run_team1_once, run_team2_pipeline
from strategy_forge.state import SessionState


async def _seed_completed_team1(locale: str = "ko") -> str:
    """Create a session whose Team 1 already completed."""
    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test-anon",
            locale=locale,
            state=SessionState.INITIATED.value,
        )
        db.add(session)
        await db.flush()

        # First: need_more_info
        await run_team1_once(
            db,
            session,
            idea_input={
                "one_liner": "교과서 기반 AI 문항 생성·자동채점 SaaS",
                "problem": "교사 문항 제작 시간 부담",
                "solution": "단원 매핑 → AI 생성 → 자동채점",
            },
        )
        # Second: complete (mock fixture returns complete fixture for attempt>=2)
        await run_team1_once(
            db, session, new_answers={"q1": "교사 B2B", "q2": "월 구독"}
        )
        await db.commit()
        return session.id


@pytest.mark.asyncio
@pytest.mark.integration
async def test_team2_reject_then_pass(app_with_db: Any) -> None:
    session_id = await _seed_completed_team1()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        accepted = await run_team2_pipeline(db, session)
        await db.commit()

    assert accepted is True

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.TEAM2_COMPLETE.value

        outputs = (
            (await db.execute(select(AgentOutput).where(AgentOutput.session_id == session_id)))
            .scalars()
            .all()
        )
        team2_outputs = [o for o in outputs if o.agent_name == "Team2_Market"]
        validator_outputs = [o for o in outputs if o.agent_name == "Team2_2_Validator"]
        # attempt 1 = reject, attempt 2 = pass → two of each
        assert len(team2_outputs) == 2
        assert len(validator_outputs) == 2

        validations = (
            (await db.execute(select(Validation).where(Validation.session_id == session_id)))
            .scalars()
            .all()
        )
        assert len(validations) == 2
        assert validations[0].passed is False  # first attempt rejected
        assert validations[1].passed is True

        events = (
            (
                await db.execute(
                    select(SessionEvent)
                    .where(SessionEvent.session_id == session_id)
                    .order_by(SessionEvent.id.asc())
                )
            )
            .scalars()
            .all()
        )
        types = [e.event_type for e in events]
        assert "rework_required" in types
        assert types.count("validation_result") == 2
        # last state should be team2_complete
        assert any(
            e.event_type == "state_changed"
            and e.payload.get("to") == SessionState.TEAM2_COMPLETE.value
            for e in events
        )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_team2_events_available_after_commit(app_with_db: Any) -> None:
    """Verify events are queryable for SSE replay."""
    session_id = await _seed_completed_team1()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        await run_team2_pipeline(db, session)
        await db.commit()

    async with sessionmaker() as db:
        events = (
            (
                await db.execute(
                    select(SessionEvent)
                    .where(SessionEvent.session_id == session_id)
                    .order_by(SessionEvent.id.asc())
                )
            )
            .scalars()
            .all()
        )
        agent_started = [e for e in events if e.event_type == "agent_started"]
        agent_completed = [e for e in events if e.event_type == "agent_completed"]
        # Team2 producer + Team2-2 validator, each called twice
        assert len(agent_started) >= 4
        assert len(agent_completed) >= 4
