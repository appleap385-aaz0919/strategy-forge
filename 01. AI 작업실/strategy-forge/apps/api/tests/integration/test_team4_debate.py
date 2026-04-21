"""End-to-end Team 4 debate: 5 rounds → Team 4-2 wins at 92 → final validation passes."""
from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import AgentOutput, DebateRound, Session, Validation
from strategy_forge.orchestrator.runner import (
    run_team1_once,
    run_team2_pipeline,
    run_team3_pipeline,
    run_team4_pipeline,
)
from strategy_forge.state import SessionState


async def _seed_through_team3() -> str:
    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test-anon",
            locale="ko",
            state=SessionState.INITIATED.value,
        )
        db.add(session)
        await db.flush()
        await run_team1_once(db, session, idea_input={"one_liner": "AI 문항 생성 SaaS"})
        await run_team1_once(db, session, new_answers={"q1": "교사 B2B"})
        await run_team2_pipeline(db, session)
        await run_team3_pipeline(db, session)
        await db.commit()
        return session.id


@pytest.mark.asyncio
@pytest.mark.integration
async def test_team4_debate_full_flow(app_with_db: Any) -> None:
    session_id = await _seed_through_team3()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        accepted = await run_team4_pipeline(db, session)
        await db.commit()

    assert accepted is True

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.TEAM4_COMPLETE.value

        rounds = (
            (
                await db.execute(
                    select(DebateRound).where(DebateRound.session_id == session_id)
                    .order_by(DebateRound.round_num.asc())
                )
            )
            .scalars()
            .all()
        )
        # 5 rounds expected (scorer fixtures say early_exit=true only on round 5)
        assert len(rounds) == 5
        # Final round: Team 4-2 should be the winner at 92
        final_scores = rounds[-1].team_scores
        assert final_scores["Team4_2_Disruptive"] == 92
        assert final_scores["Team4_1_Orthodox"] < 92
        winner = max(final_scores, key=final_scores.get)
        assert winner == "Team4_2_Disruptive"

        # Each round should have exactly 3 strategy outputs + 1 scorer output
        outputs = (
            (
                await db.execute(
                    select(AgentOutput).where(AgentOutput.session_id == session_id)
                )
            )
            .scalars()
            .all()
        )
        strategy_outputs = [
            o for o in outputs if o.agent_name.startswith("Team4_") and o.agent_name.endswith(("Orthodox", "Disruptive", "Platform"))
        ]
        scorer_outputs = [o for o in outputs if o.agent_name == "Team4_4_Scorer"]
        final_val_outputs = [o for o in outputs if o.agent_name == "Team4_4_FinalValidator"]
        assert len(strategy_outputs) == 15  # 3 teams * 5 rounds
        assert len(scorer_outputs) == 5
        assert len(final_val_outputs) == 1

        validations = (
            (
                await db.execute(
                    select(Validation).where(
                        Validation.session_id == session_id,
                        Validation.validator_name == "Team4_4_FinalValidator",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(validations) == 1
        assert validations[0].passed is True
        assert validations[0].target_agent == "Team4_2_Disruptive"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debate_scores_monotonic_trend(app_with_db: Any) -> None:
    """Winner team scores should trend upward across rounds (mock scenario)."""
    session_id = await _seed_through_team3()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        await run_team4_pipeline(db, session)
        await db.commit()

    async with sessionmaker() as db:
        rounds = (
            (
                await db.execute(
                    select(DebateRound)
                    .where(DebateRound.session_id == session_id)
                    .order_by(DebateRound.round_num.asc())
                )
            )
            .scalars()
            .all()
        )
        winner_scores = [r.team_scores["Team4_2_Disruptive"] for r in rounds]
        # 62 → 73 → 82 → 89 → 92 per fixtures
        assert winner_scores == sorted(winner_scores)
        assert winner_scores[0] < winner_scores[-1]
        assert winner_scores[-1] >= 90
