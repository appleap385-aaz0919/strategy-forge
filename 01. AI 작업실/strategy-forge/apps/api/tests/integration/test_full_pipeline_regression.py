"""Full-pipeline regression test — simulates 3 distinct user sessions
running end-to-end in mock mode.

Each test:
1. Creates a session
2. Submits an idea
3. Walks Team 1 → 2 → 3 → 4 → 5
4. Verifies session reaches COMPLETED with a downloadable report

Covers spec acceptance criteria AC-1 (happy path), AC-3 (reject-then-pass),
AC-4 (debate early exit). Forms the basis of Phase 8 regression CI.
"""
from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import AgentOutput, Session, Validation
from strategy_forge.orchestrator.runner import (
    run_team1_once,
    run_team2_pipeline,
    run_team3_pipeline,
    run_team4_pipeline,
    run_team5_pipeline,
)
from strategy_forge.state import SessionState


async def _run_full_pipeline(idea: dict[str, str]) -> str:
    """Run every phase end-to-end in mock mode. Returns the session id."""
    async with sessionmaker() as db:
        session = Session(
            anon_user_id="regression-anon",
            locale="ko",
            state=SessionState.INITIATED.value,
        )
        db.add(session)
        await db.flush()

        # Team 1: first submission → need_more_info, then answers → complete
        await run_team1_once(db, session, idea_input=idea)
        await run_team1_once(
            db, session, new_answers={"q1": "교사 B2B", "q2": "월 구독"}
        )
        assert session.state == SessionState.TEAM1_COMPLETE.value

        # Team 2 (reject then pass)
        ok = await run_team2_pipeline(db, session)
        assert ok is True
        assert session.state == SessionState.TEAM2_COMPLETE.value

        # Team 3 (reject then pass)
        ok = await run_team3_pipeline(db, session)
        assert ok is True
        assert session.state == SessionState.TEAM3_COMPLETE.value

        # Team 4 debate (5 rounds → Team 4-2 wins at 92 → final validator passes)
        ok = await run_team4_pipeline(db, session)
        assert ok is True
        assert session.state == SessionState.TEAM4_COMPLETE.value

        # Team 5 final report
        ok = await run_team5_pipeline(db, session)
        assert ok is True
        assert session.state == SessionState.COMPLETED.value

        await db.commit()
        return session.id


@pytest.mark.asyncio
@pytest.mark.integration
@pytest.mark.parametrize(
    "idea",
    [
        pytest.param(
            {"one_liner": "AI 문항 생성·자동채점 교육 SaaS"},
            id="sample01_education",
        ),
        pytest.param(
            {
                "one_liner": "시니어 대상 간편 투약 관리 IoT 서비스",
                "problem": "복약 순응도 부족",
                "solution": "IoT 디스펜서 + 모바일 앱",
            },
            id="sample02_senior_iot",
        ),
        pytest.param(
            {
                "one_liner": "소상공인 대상 SNS 콘텐츠 자동 생성 SaaS",
                "target": "지방 소상공인",
            },
            id="sample03_saas",
        ),
    ],
)
async def test_full_pipeline_e2e_mock(app_with_db: Any, idea: dict[str, str]) -> None:
    """Full E2E mock pipeline for 3 distinct ideas reaches COMPLETED state
    with a report produced."""
    session_id = await _run_full_pipeline(idea)

    async with sessionmaker() as db:
        # Final state
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.COMPLETED.value

        # All 5 teams produced outputs
        outputs = (
            (
                await db.execute(
                    select(AgentOutput).where(AgentOutput.session_id == session_id)
                )
            )
            .scalars()
            .all()
        )
        agent_names = {o.agent_name for o in outputs}
        assert "Team1_Intake" in agent_names
        assert "Team2_Market" in agent_names
        assert "Team2_2_Validator" in agent_names
        assert "Team3_Feasibility" in agent_names
        assert "Team3_2_Validator" in agent_names
        # Team 4 strategists (3 teams × 5 rounds)
        assert "Team4_1_Orthodox" in agent_names
        assert "Team4_2_Disruptive" in agent_names
        assert "Team4_3_Platform" in agent_names
        assert "Team4_4_Scorer" in agent_names
        assert "Team4_4_FinalValidator" in agent_names
        assert "Team5_Reporter" in agent_names

        # Final report was saved
        team5 = next(o for o in outputs if o.agent_name == "Team5_Reporter")
        assert team5.content_md is not None
        assert "Part 0" in team5.content_md
        assert "Part 9" in team5.content_md

        # Validations
        validations = (
            (
                await db.execute(
                    select(Validation).where(Validation.session_id == session_id)
                )
            )
            .scalars()
            .all()
        )
        # Team 2 (2), Team 3 (2), Team 4 final (1) = 5 validations
        assert len(validations) == 5
        # Final validation must be passed
        final_val = next(
            v for v in validations if v.validator_name == "Team4_4_FinalValidator"
        )
        assert final_val.passed is True

        # Total cost reasonable (mock → non-trivial but finite)
        assert 0 < float(session.total_cost_usd) < 30.0


@pytest.mark.asyncio
@pytest.mark.integration
async def test_pipeline_preserves_event_audit_trail(app_with_db: Any) -> None:
    """Every state change and agent interaction must be logged."""
    from strategy_forge.models.session import SessionEvent

    session_id = await _run_full_pipeline({"one_liner": "AI 문항 SaaS"})

    async with sessionmaker() as db:
        events = (
            (
                await db.execute(
                    select(SessionEvent).where(SessionEvent.session_id == session_id)
                )
            )
            .scalars()
            .all()
        )
        types = {e.event_type for e in events}
        # Key event types must be present
        for required in (
            "state_changed",
            "agent_started",
            "agent_completed",
            "validation_result",
            "rework_required",
            "session_completed",
        ):
            assert required in types, f"missing event type: {required}"
