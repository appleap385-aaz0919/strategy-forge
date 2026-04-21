"""End-to-end Team 5 report generation + download endpoints."""
from __future__ import annotations

from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import AgentOutput, Session
from strategy_forge.orchestrator.runner import (
    run_team1_once,
    run_team2_pipeline,
    run_team3_pipeline,
    run_team4_pipeline,
    run_team5_pipeline,
)
from strategy_forge.reports.markdown_to_docx import markdown_to_docx
from strategy_forge.state import SessionState


async def _seed_through_team4() -> str:
    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test-anon",
            locale="ko",
            state=SessionState.INITIATED.value,
        )
        db.add(session)
        await db.flush()
        await run_team1_once(db, session, idea_input={"one_liner": "AI 문항 SaaS"})
        await run_team1_once(db, session, new_answers={"q1": "교사"})
        await run_team2_pipeline(db, session)
        await run_team3_pipeline(db, session)
        await run_team4_pipeline(db, session)
        await db.commit()
        return session.id


@pytest.mark.asyncio
@pytest.mark.integration
async def test_team5_generates_report_and_completes_session(
    app_with_db: Any,
) -> None:
    session_id = await _seed_through_team4()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.TEAM4_COMPLETE.value
        ok = await run_team5_pipeline(db, session)
        await db.commit()
    assert ok is True

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.COMPLETED.value

        report = (
            await db.execute(
                select(AgentOutput).where(
                    AgentOutput.session_id == session_id,
                    AgentOutput.agent_name == "Team5_Reporter",
                )
            )
        ).scalar_one()
        assert report.content_md is not None
        assert "Part 0" in report.content_md
        assert "Part 9" in report.content_md
        assert report.structured["part_count"] >= 10


@pytest.mark.asyncio
@pytest.mark.integration
async def test_report_md_download(app_with_db: Any) -> None:
    session_id = await _seed_through_team4()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        await run_team5_pipeline(db, session)
        await db.commit()
        anon_id = session.anon_user_id

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        cookies={"sf_anon_id": anon_id},
    ) as client:
        r = await client.get(f"/sessions/{session_id}/report.md")
        assert r.status_code == 200
        assert "Executive Summary" in r.text or "Part 0" in r.text
        disposition = r.headers.get("content-disposition", "")
        assert "strategy-forge-report-" in disposition
        assert ".md" in disposition


@pytest.mark.asyncio
@pytest.mark.integration
async def test_report_docx_download(app_with_db: Any) -> None:
    session_id = await _seed_through_team4()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        await run_team5_pipeline(db, session)
        await db.commit()
        anon_id = session.anon_user_id

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        cookies={"sf_anon_id": anon_id},
    ) as client:
        r = await client.get(f"/sessions/{session_id}/report.docx")
        assert r.status_code == 200
        # DOCX files are ZIP archives — check magic bytes
        assert r.content[:4] == b"PK\x03\x04"
        assert "wordprocessingml" in r.headers.get("content-type", "")


@pytest.mark.asyncio
@pytest.mark.integration
async def test_report_md_404_before_team5(app_with_db: Any) -> None:
    """Report endpoints must 404 before Team 5 has produced output."""
    session_id = await _seed_through_team4()  # stops at TEAM4_COMPLETE

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        anon_id = session.anon_user_id

    async with AsyncClient(
        transport=ASGITransport(app=app_with_db),
        base_url="http://test",
        cookies={"sf_anon_id": anon_id},
    ) as client:
        r = await client.get(f"/sessions/{session_id}/report.md")
        assert r.status_code == 404


def test_markdown_to_docx_renders_headings_tables_lists() -> None:
    """Unit test for the pure-Python DOCX converter."""
    md = (
        "# Title\n\n"
        "## Section A\n\n"
        "Paragraph with **bold** and *italic* and `code`.\n\n"
        "- bullet 1\n- bullet 2\n\n"
        "1. first\n2. second\n\n"
        "| Col1 | Col2 |\n|------|------|\n| A | B |\n| C | D |\n\n"
        "> blockquote sample\n"
    )
    data = markdown_to_docx(md)
    assert len(data) > 500
    assert data[:4] == b"PK\x03\x04"
