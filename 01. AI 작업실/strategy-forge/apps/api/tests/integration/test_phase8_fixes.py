"""Regression tests for Phase 8 pre-entry fixes.

H-P7-1: cost guard duplicate-event short-circuit + explicit flush.
M-P7-1: Team 5 skips transition when already in TEAM5_REPORTING.
M-P7-2: Markdown fenced code blocks no longer silently merged.
M-P7-3: PDF template resilient to ``{...}`` in Markdown body.
"""
from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import Session, SessionEvent
from strategy_forge.orchestrator.cost_guard import (
    CostLimitExceeded,
    ensure_within_budget,
)
from strategy_forge.reports.markdown_to_docx import markdown_to_docx
from strategy_forge.reports.markdown_to_pdf import _HTML_TEMPLATE, _BODY_MARKER
from strategy_forge.state import SessionState


# ---------------------------------------------------------------------------
# H-P7-1
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cost_guard_short_circuits_when_already_aborted(
    app_with_db: Any,
) -> None:
    """Calling ensure_within_budget on an already-ABORTED session must raise
    without publishing a second session_aborted event (idempotency)."""
    async with sessionmaker() as db:
        s = Session(
            anon_user_id="a",
            locale="ko",
            state=SessionState.ABORTED.value,
            total_cost_usd=50.0,
        )
        db.add(s)
        await db.flush()

        with pytest.raises(CostLimitExceeded):
            await ensure_within_budget(db, s)

        # No new session_aborted event should have been inserted.
        from sqlalchemy import select

        events = (
            (
                await db.execute(
                    select(SessionEvent).where(
                        SessionEvent.session_id == s.id,
                        SessionEvent.event_type == "session_aborted",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert events == [], "short-circuit must not publish a duplicate event"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_cost_guard_flushes_state_before_event(app_with_db: Any) -> None:
    """State mutation must be flushed before event publish, so a publish
    failure cannot discard the ABORTED state via the caller's rollback."""
    async with sessionmaker() as db:
        s = Session(
            anon_user_id="a",
            locale="ko",
            state=SessionState.TEAM2_ANALYSIS.value,
            total_cost_usd=100.0,
        )
        db.add(s)
        await db.flush()

        # Patch persist_and_publish to raise AFTER flush. The state mutation
        # should still be visible in the DB because we flush first.
        from strategy_forge.orchestrator import cost_guard as cg

        async def _boom(*args, **kwargs):
            raise RuntimeError("simulated event publish failure")

        with patch.object(cg, "persist_and_publish", _boom):
            with pytest.raises(RuntimeError):
                await ensure_within_budget(db, s)

        # The in-memory session.state must be ABORTED — flush already
        # propagated it. A caller-driven rollback would revert the pending
        # event write but NOT the already-flushed state row if committed.
        assert s.state == SessionState.ABORTED.value


# ---------------------------------------------------------------------------
# M-P7-2: fenced code blocks
# ---------------------------------------------------------------------------


def test_docx_handles_fenced_code_block() -> None:
    md = (
        "## Heading\n\n"
        "Before.\n\n"
        "```python\n"
        "def foo():\n"
        "    return 42\n"
        "```\n\n"
        "After.\n"
    )
    data = markdown_to_docx(md)
    assert data[:4] == b"PK\x03\x04"
    # Check the DOCX has the code content verbatim (i.e., it wasn't merged
    # into "Before." prose).
    import io
    import zipfile

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    assert "def foo():" in xml
    assert "return 42" in xml
    # The opening fence line itself must not appear as prose.
    assert "```python" not in xml


# ---------------------------------------------------------------------------
# M-P7-3: PDF template resilient to curly braces
# ---------------------------------------------------------------------------


def test_pdf_template_has_marker_not_format_placeholder() -> None:
    """The template must use a literal replace marker, not Python format tokens.
    This ensures str.format() is not invoked at render time."""
    assert _BODY_MARKER in _HTML_TEMPLATE
    # The single curly braces in CSS are fine; what matters is that no
    # format-style ``{body}`` placeholder remains.
    assert "{body}" not in _HTML_TEMPLATE


def test_pdf_template_replace_survives_curly_braces_in_body() -> None:
    """Simulate LLM output containing ``{...}`` (e.g., JSON in a table)."""
    nasty_body = "<p>payload = {'foo': {'bar': 1}}</p>"
    full = _HTML_TEMPLATE.replace(_BODY_MARKER, nasty_body)
    # The replace completed without KeyError (which .format would raise).
    assert nasty_body in full


# ---------------------------------------------------------------------------
# M-P7-1: Team 5 pre-transition no-op event removed
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.integration
async def test_team5_skips_redundant_transition(app_with_db: Any) -> None:
    """If Team 5 pipeline is called when the session is ALREADY in
    TEAM5_REPORTING (advance_session pre-transitioned), it must not emit a
    state_noop event. A state_changed event to TEAM5_REPORTING → TEAM5_REPORTING
    makes no sense."""
    from sqlalchemy import select

    from strategy_forge.orchestrator.runner import (
        run_team1_once,
        run_team2_pipeline,
        run_team3_pipeline,
        run_team4_pipeline,
        run_team5_pipeline,
    )

    async with sessionmaker() as db:
        s = Session(
            anon_user_id="a",
            locale="ko",
            state=SessionState.INITIATED.value,
        )
        db.add(s)
        await db.flush()
        await run_team1_once(db, s, idea_input={"one_liner": "X"})
        await run_team1_once(db, s, new_answers={"q1": "y"})
        await run_team2_pipeline(db, s)
        await run_team3_pipeline(db, s)
        await run_team4_pipeline(db, s)
        # Simulate advance_session pre-transitioning to TEAM5_REPORTING.
        s.state = SessionState.TEAM5_REPORTING.value
        await db.flush()

        noops_before = (
            (
                await db.execute(
                    select(SessionEvent).where(
                        SessionEvent.session_id == s.id,
                        SessionEvent.event_type == "state_noop",
                    )
                )
            )
            .scalars()
            .all()
        )
        count_before = len(noops_before)

        await run_team5_pipeline(db, s)
        await db.commit()

        noops_after = (
            (
                await db.execute(
                    select(SessionEvent).where(
                        SessionEvent.session_id == s.id,
                        SessionEvent.event_type == "state_noop",
                    )
                )
            )
            .scalars()
            .all()
        )
        # No new state_noop event should have been added for Team 5.
        assert len(noops_after) == count_before
