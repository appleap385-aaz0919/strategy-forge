"""End-to-end Team 3 pipeline: reject → rework → pass + XLSX generation."""
from __future__ import annotations

from typing import Any

import pytest
from openpyxl import load_workbook
from sqlalchemy import select

from strategy_forge.db.session import sessionmaker
from strategy_forge.models.session import AgentOutput, Session, Validation
from strategy_forge.orchestrator.runner import (
    run_team1_once,
    run_team2_pipeline,
    run_team3_pipeline,
)
from strategy_forge.reports.financial_xlsx import build_financial_workbook
from strategy_forge.state import SessionState


async def _seed_through_team2() -> str:
    async with sessionmaker() as db:
        session = Session(
            anon_user_id="test-anon",
            locale="ko",
            state=SessionState.INITIATED.value,
        )
        db.add(session)
        await db.flush()
        await run_team1_once(
            db,
            session,
            idea_input={"one_liner": "AI 문항 생성 교육 SaaS"},
        )
        await run_team1_once(db, session, new_answers={"q1": "교사 B2B"})
        await run_team2_pipeline(db, session)
        await db.commit()
        return session.id


@pytest.mark.asyncio
@pytest.mark.integration
async def test_team3_reject_then_pass(app_with_db: Any) -> None:
    session_id = await _seed_through_team2()

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        accepted = await run_team3_pipeline(db, session)
        await db.commit()

    assert accepted is True

    async with sessionmaker() as db:
        session = (
            await db.execute(select(Session).where(Session.id == session_id))
        ).scalar_one()
        assert session.state == SessionState.TEAM3_COMPLETE.value

        team3_outputs = (
            (
                await db.execute(
                    select(AgentOutput).where(
                        AgentOutput.session_id == session_id,
                        AgentOutput.agent_name == "Team3_Feasibility",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(team3_outputs) == 2
        # Accepted (second) output has structured data populated.
        accepted_out = team3_outputs[-1]
        assert accepted_out.structured.get("scorecard", {}).get("total", 0) > 0
        assert accepted_out.structured.get("recommendation") in ("Go", "Hold", "Pivot", "Drop")

        team3_validations = (
            (
                await db.execute(
                    select(Validation).where(
                        Validation.session_id == session_id,
                        Validation.target_agent == "Team3_Feasibility",
                    )
                )
            )
            .scalars()
            .all()
        )
        assert len(team3_validations) == 2
        assert team3_validations[0].passed is False
        assert team3_validations[1].passed is True


@pytest.mark.asyncio
@pytest.mark.integration
async def test_financial_xlsx_generation() -> None:
    sample = {
        "recommended_model": "하이브리드",
        "unit_economics": {
            "arpu_monthly_krw": 9900,
            "cac_krw": 75000,
            "ltv_krw": 158400,
            "ltv_cac_ratio": 2.1,
            "payback_months": 10,
            "gross_margin_pct": 85,
        },
        "financials": {
            "bear":  {"year1_revenue_krw": 1, "year3_revenue_krw": 2, "year3_ebitda_krw": -1},
            "base":  {"year1_revenue_krw": 3, "year3_revenue_krw": 4, "year3_ebitda_krw": 5},
            "bull":  {"year1_revenue_krw": 7, "year3_revenue_krw": 8, "year3_ebitda_krw": 9},
        },
        "investment": {"irr_pct": 48, "npv_krw": 1800000000, "payback_years": 2.8},
        "scorecard": {
            "market_attractiveness": 18, "profitability": 17, "growth": 14,
            "competitive_edge": 12, "executability": 8, "capital_efficiency": 9,
            "risk": 8, "total": 73,
        },
        "recommendation": "Go",
        "kill_criteria": ["12개월 유료 학교 10개 미달", "이탈률 8% 초과"],
    }
    data = build_financial_workbook(sample, session_id="test-xxx")
    assert len(data) > 1000

    import io

    wb = load_workbook(io.BytesIO(data))
    assert set(wb.sheetnames) == {"Summary", "Financials", "KillCriteria"}
    assert wb["Summary"]["B4"].value == "9,900"
    # Scorecard total lives in Summary; confirm the 73 shows up.
    total_cell = next(
        (c for row in wb["Summary"].iter_rows() for c in row if c.value == 73),
        None,
    )
    assert total_cell is not None
