"""Regression tests for the three CRITICAL fixes identified in the
Phase 6 pre-entry audit.

C-1: Debate engine must not crash on empty / non-integer scores.
C-2: Background pipeline failures must transition the session to FAILED.
C-3: ``get_settings_cached`` hack removed — ``get_settings`` imported directly.
"""
from __future__ import annotations

from typing import Any

import pytest
from sqlalchemy import select

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import Session, SessionEvent
from strategy_forge.orchestrator.debate import DebateScoringError, run_debate
from strategy_forge.orchestrator.runner import run_team1_once
from strategy_forge.state import SessionState


# ---------------------------------------------------------------------------
# C-1: DebateScoringError on empty scores
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debate_raises_typed_error_when_scorer_returns_no_scores(
    app_with_db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If the scorer returns an empty dict, run_debate must raise DebateScoringError
    rather than crashing on max([]). The caller (run_team4_pipeline) can then
    abort the session cleanly."""
    from strategy_forge.agents import team4_strategists as t4_mod

    async def _empty_run(self, inp):  # type: ignore[no-untyped-def]
        from strategy_forge.agents.base import AgentOutput
        from strategy_forge.llm.tracker import CallUsage
        return AgentOutput(
            agent=self.name,
            content="",
            structured={"round_num": 1, "team_scores": {}},
            references=[],
            usage=CallUsage.from_counts(
                model=self.model, input_tokens=0, output_tokens=0, duration_sec=0.0
            ),
            raw_response={},
        )

    # Only override the scorer; strategy agents keep their normal fixtures.
    monkeypatch.setattr(t4_mod.Team4ScorerAgent, "run", _empty_run)

    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test",
            locale="ko",
            state=SessionState.TEAM4_DEBATE.value,
        )
        db.add(session)
        await db.flush()

        with pytest.raises(DebateScoringError):
            await run_debate(
                db,
                session,
                debate_attempt=1,
                idea_spec={"one_liner": "X"},
                market_structured={},
                feasibility_structured={},
                max_rounds=1,
            )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_debate_skips_non_integer_scores_with_warning(
    app_with_db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Non-integer score values must be skipped (not crash the int(v) cast)."""
    from strategy_forge.agents import team4_strategists as t4_mod

    async def _mixed_run(self, inp):  # type: ignore[no-untyped-def]
        from strategy_forge.agents.base import AgentOutput
        from strategy_forge.llm.tracker import CallUsage
        # Two valid ints + one malformed value. The malformed one must be skipped.
        return AgentOutput(
            agent=self.name,
            content="",
            structured={
                "round_num": 1,
                "team_scores": {
                    "Team4_1_Orthodox": 80,
                    "Team4_2_Disruptive": 92,
                    "Team4_3_Platform": "N/A",
                },
            },
            references=[],
            usage=CallUsage.from_counts(
                model=self.model, input_tokens=0, output_tokens=0, duration_sec=0.0
            ),
            raw_response={},
        )

    monkeypatch.setattr(t4_mod.Team4ScorerAgent, "run", _mixed_run)

    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test",
            locale="ko",
            state=SessionState.TEAM4_DEBATE.value,
        )
        db.add(session)
        await db.flush()

        result = await run_debate(
            db,
            session,
            debate_attempt=1,
            idea_spec={"one_liner": "X"},
            market_structured={},
            feasibility_structured={},
            max_rounds=1,
        )
        # Early exit at 92; winner is Team4_2_Disruptive. Platform skipped.
        assert result.winner_agent == "Team4_2_Disruptive"
        assert result.winner_score == 92
        assert "Team4_3_Platform" not in result.final_scores


# ---------------------------------------------------------------------------
# C-2: Background task failure -> FAILED state
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_background_pipeline_failure_marks_session_failed(
    app_with_db: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If run_team2_pipeline raises inside the background wrapper, the session
    must end up in state=FAILED with a session_aborted SSE event recorded."""
    from strategy_forge.api import sessions as sessions_api

    # Seed a session through Team 1 complete.
    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test",
            locale="ko",
            state=SessionState.INITIATED.value,
        )
        db.add(session)
        await db.flush()
        await run_team1_once(db, session, idea_input={"one_liner": "AI 문항"})
        await run_team1_once(db, session, new_answers={"q1": "교사"})
        await db.commit()
        session_id = session.id

    async def _boom(db, s):  # type: ignore[no-untyped-def]
        raise RuntimeError("simulated team2 crash")

    monkeypatch.setattr(sessions_api, "run_team2_pipeline", _boom)
    await sessions_api._run_team2_in_background(session_id)

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.FAILED.value

        events = (
            (
                await db.execute(
                    select(SessionEvent).where(SessionEvent.session_id == session_id)
                )
            )
            .scalars()
            .all()
        )
        aborted = [e for e in events if e.event_type == "session_aborted"]
        assert len(aborted) == 1
        assert "team2_background_failed" in aborted[0].payload.get("reason", "")


# ---------------------------------------------------------------------------
# C-3: get_settings imported directly (no hack)
# ---------------------------------------------------------------------------


def test_runner_imports_get_settings_directly() -> None:
    """The ``get_settings_cached`` workaround must no longer exist."""
    from strategy_forge.orchestrator import runner

    assert not hasattr(runner, "get_settings_cached"), (
        "get_settings_cached hack should be removed; import get_settings directly."
    )
    assert hasattr(runner, "get_settings"), (
        "get_settings should be imported at module top."
    )
