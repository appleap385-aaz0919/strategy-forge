"""Orchestrator — state transitions + agent invocation.

Phase 2: Team 1 loop.
Phase 3: adds Team 2 producer-validator loop, auto-chained after Team 1 completes.
"""
from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.agents.base import AgentInput
from strategy_forge.agents.team1_intake import Team1IntakeAgent
from strategy_forge.agents.team2_2_validator import Team2ValidatorAgent
from strategy_forge.agents.team2_market import Team2MarketAgent
from strategy_forge.agents.team3_2_validator import Team3ValidatorAgent
from strategy_forge.agents.team3_feasibility import Team3FeasibilityAgent
from strategy_forge.agents.team4_strategists import Team4FinalValidatorAgent
from strategy_forge.agents.team5_reporter import Team5ReporterAgent
from strategy_forge.events.bus import persist_and_publish
from strategy_forge.events.types import Event
from strategy_forge.logging_setup import get_logger
from strategy_forge.models.session import (
    AgentOutput as AgentOutputModel,
)
from strategy_forge.models.session import (
    IdeaSpec,
    Session,
    SessionEvent,
    Validation,
)
from strategy_forge.config import get_settings
from strategy_forge.orchestrator.cost_guard import (
    CostLimitExceeded,
    ensure_within_budget,
)
from strategy_forge.orchestrator.debate import DebateScoringError, run_debate
from strategy_forge.orchestrator.validation_loop import run_with_validation
from strategy_forge.state import ALLOWED_TRANSITIONS, SessionState

logger = get_logger(__name__)


async def transition(
    db: AsyncSession,
    session: Session,
    target: SessionState,
    *,
    payload: dict[str, Any] | None = None,
) -> None:
    """Validate + record a state transition with an SSE event."""
    current = SessionState(session.state)
    if target != current and target not in ALLOWED_TRANSITIONS.get(current, set()):
        raise ValueError(f"Invalid transition: {current} -> {target}")
    from_state = session.state
    session.state = target.value
    if from_state != target.value:
        await persist_and_publish(
            db,
            event=Event(
                type="state_changed",
                session_id=session.id,
                payload={"from": from_state, "to": target.value, **(payload or {})},
            ),
        )
    # No-op transitions (target == current) are silently ignored. Previously
    # we wrote a ``state_noop`` row for debugging, but that broke the SSE
    # EventEnvelope literal schema — the type isn't in the public enum.


# ---------------------------------------------------------------------------
# Team 1
# ---------------------------------------------------------------------------


def _compose_team1_message(
    idea: dict[str, Any] | None,
    partial_spec: dict[str, Any] | None,
    accumulated_answers: dict[str, Any] | None,
    attempt: int,
) -> str:
    lines: list[str] = [f"[시도 번호] {attempt}"]
    if idea:
        lines += ["\n[사용자 아이디어 입력]", json.dumps(idea, ensure_ascii=False, indent=2)]
    if partial_spec:
        lines += [
            "\n[현재까지 파악된 partial_spec]",
            json.dumps(partial_spec, ensure_ascii=False, indent=2),
        ]
    if accumulated_answers:
        lines += [
            "\n[추가 질문 답변 누적]",
            json.dumps(accumulated_answers, ensure_ascii=False, indent=2),
        ]
    lines.append(
        "\n체크리스트를 기준으로 완전성을 판단하고, 지정한 JSON 스키마에 맞춰 답하세요."
    )
    return "\n".join(lines)


async def _latest_idea_spec(db: AsyncSession, session_id: str) -> IdeaSpec | None:
    stmt = (
        select(IdeaSpec)
        .where(IdeaSpec.session_id == session_id)
        .order_by(IdeaSpec.created_at.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    return res.scalar_one_or_none()


async def run_team1_once(
    db: AsyncSession,
    session: Session,
    *,
    idea_input: dict[str, Any] | None = None,
    new_answers: dict[str, str] | None = None,
    max_attempts: int = 3,
    scenario_override: str | None = None,
) -> IdeaSpec:
    prior = await _latest_idea_spec(db, session.id)
    prior_partial = prior.spec if prior else {}
    prior_answers = prior.accumulated_answers if prior else {}
    attempt = (prior.attempt + 1) if prior else 1

    merged_answers = {**(prior_answers or {}), **(new_answers or {})}

    await transition(db, session, SessionState.TEAM1_INTAKE)

    agent = Team1IntakeAgent()
    scenario = scenario_override or (
        "complete" if (attempt >= 2 or merged_answers) else "need_more_info"
    )

    await persist_and_publish(
        db,
        event=Event(
            type="agent_started",
            session_id=session.id,
            payload={"agent": agent.name, "attempt": attempt},
        ),
    )

    output = await agent.run(
        AgentInput(
            user_message=_compose_team1_message(
                idea=idea_input,
                partial_spec=prior_partial,
                accumulated_answers=merged_answers,
                attempt=attempt,
            ),
            locale=session.locale,
            variables={"scenario": scenario},
        )
    )
    output_row = AgentOutputModel(
        session_id=session.id,
        agent_name=agent.name,
        attempt=attempt,
        model=agent.model,
        content_md=output.content,
        structured=output.structured,
        references=output.references,
        input_tokens=output.usage.input_tokens,
        output_tokens=output.usage.output_tokens,
        cost_usd=float(output.usage.cost_usd),
        duration_sec=float(output.usage.duration_sec),
        raw_response=output.raw_response,
    )
    db.add(output_row)
    session.total_input_tokens += output.usage.input_tokens
    session.total_output_tokens += output.usage.output_tokens
    session.total_cost_usd = float(session.total_cost_usd) + float(output.usage.cost_usd)
    await db.flush()

    await persist_and_publish(
        db,
        event=Event(
            type="agent_completed",
            session_id=session.id,
            payload={
                "agent": agent.name,
                "attempt": attempt,
                "output_id": output_row.id,
                "cost_usd": output.usage.cost_usd,
            },
        ),
    )

    structured = output.structured
    status = str(structured.get("status", "need_more_info"))

    if status != "complete" and attempt >= max_attempts:
        forced_spec = structured.get("partial_spec") or prior_partial or {}
        idea_row = IdeaSpec(
            session_id=session.id,
            status="complete",
            spec=forced_spec,
            questions=[],
            accumulated_answers=merged_answers,
            attempt=attempt,
        )
        db.add(idea_row)
        await transition(
            db,
            session,
            SessionState.TEAM1_COMPLETE,
            payload={"forced": True, "reason": "max_attempts_exhausted"},
        )
        return idea_row

    if status == "complete":
        idea_row = IdeaSpec(
            session_id=session.id,
            status="complete",
            spec=structured.get("idea_spec") or {},
            questions=[],
            accumulated_answers=merged_answers,
            attempt=attempt,
        )
        db.add(idea_row)
        await transition(db, session, SessionState.TEAM1_COMPLETE)
        return idea_row

    # Fallback: if the LLM returned ``need_more_info`` but no questions (e.g.
    # response truncated at max_tokens, or JSON parse fell through to
    # defaults), inject a minimal question set from the checklist instead of
    # trapping the user in an un-answerable "0 questions" screen.
    llm_questions = list(structured.get("questions", []))
    questions_for_row = llm_questions or _fallback_intake_questions(
        structured.get("partial_spec") or prior_partial or {}
    )
    idea_row = IdeaSpec(
        session_id=session.id,
        status="need_more_info",
        spec=structured.get("partial_spec") or {},
        questions=questions_for_row,
        accumulated_answers=merged_answers,
        attempt=attempt,
    )
    db.add(idea_row)
    await transition(db, session, SessionState.TEAM1_AWAITING_USER)
    return idea_row


_FALLBACK_INTAKE_FIELDS: tuple[tuple[str, str], ...] = (
    ("target", "타겟 고객 세그먼트와 그들의 주요 페인포인트는 무엇인가요?"),
    ("revenue_model", "어떻게 수익을 낼 계획인가요? (가격·과금 구조)"),
    ("competition", "가장 가까운 경쟁·유사 서비스는 무엇이고, 차별점은 무엇인가요?"),
    ("capability", "창업자 또는 팀이 가진 핵심 역량과 부족한 리소스는 무엇인가요?"),
    ("goals", "1년·3년 후 달성하고 싶은 핵심 지표나 목표는 무엇인가요?"),
)


def _fallback_intake_questions(partial_spec: dict[str, Any]) -> list[str]:
    """Generic checklist-based questions used when the LLM response is
    malformed or truncated. Picks fields that aren't populated in partial_spec
    so we don't ask about things the user already provided.
    """
    missing = [q for key, q in _FALLBACK_INTAKE_FIELDS if not partial_spec.get(key)]
    return missing[:3] if missing else [q for _, q in _FALLBACK_INTAKE_FIELDS[:3]]


# ---------------------------------------------------------------------------
# Team 2 (Phase 3)
# ---------------------------------------------------------------------------


async def run_team2_pipeline(
    db: AsyncSession,
    session: Session,
) -> bool:
    """Run Team 2 producer + Team 2-2 validator with a 3-retry loop.

    Returns True if the output was accepted; False if 3 attempts were rejected
    (session transitions to ``aborted``).
    """
    idea = await _latest_idea_spec(db, session.id)
    idea_spec = idea.spec if idea else {}

    producer = Team2MarketAgent()
    validator = Team2ValidatorAgent()

    def build_message(attempt: int, rework_feedback: dict[str, Any] | None) -> str:
        parts = [
            f"[시장성 분석 시도] {attempt}",
            "\n[사업 아이디어 명세]",
            json.dumps(idea_spec, ensure_ascii=False, indent=2),
        ]
        if rework_feedback:
            parts += [
                "\n[직전 검증 반려 사유]",
                json.dumps(rework_feedback, ensure_ascii=False, indent=2),
            ]
        parts.append(
            "\n위 아이디어에 대해 시장성 분석 보고서(10개 섹션)와 구조화 JSON을 출력하세요."
        )
        return "\n".join(parts)

    result = await run_with_validation(
        db,
        session,
        producer=producer,
        validator=validator,
        build_producer_message=build_message,
        states_producer=(
            SessionState.TEAM2_ANALYSIS,
            SessionState.TEAM2_VALIDATION,
            SessionState.TEAM2_REWORK,
        ),
        success_state=SessionState.TEAM2_COMPLETE,
    )

    if not result.accepted:
        await transition(
            db,
            session,
            SessionState.ABORTED,
            payload={
                "reason": "team2_max_rework_exhausted",
                "best_score": result.best_score,
                "best_output_id": result.best_output_id,
            },
        )
        await persist_and_publish(
            db,
            event=Event(
                type="session_aborted",
                session_id=session.id,
                payload={
                    "reason": "team2_max_rework_exhausted",
                    "best_score": result.best_score,
                    "best_output_id": result.best_output_id,
                    "last_validation": result.last_validation,
                },
            ),
        )
    return result.accepted


# ---------------------------------------------------------------------------
# Team 3 (Phase 4)
# ---------------------------------------------------------------------------


async def _latest_output_content(
    db: AsyncSession, session_id: str, agent_name: str
) -> tuple[str, dict[str, Any]]:
    """Return (content_md, structured) for the latest output of ``agent_name``."""
    stmt = (
        select(AgentOutputModel)
        .where(
            AgentOutputModel.session_id == session_id,
            AgentOutputModel.agent_name == agent_name,
        )
        .order_by(AgentOutputModel.attempt.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    row = res.scalar_one_or_none()
    if not row:
        return "", {}
    return row.content_md or "", row.structured or {}


async def run_team3_pipeline(
    db: AsyncSession,
    session: Session,
) -> bool:
    """Team 3 producer + Team 3-2 validator with a 3-retry loop."""
    idea = await _latest_idea_spec(db, session.id)
    idea_spec = idea.spec if idea else {}
    market_content, market_structured = await _latest_output_content(
        db, session.id, "Team2_Market"
    )

    producer = Team3FeasibilityAgent()
    validator = Team3ValidatorAgent()

    def build_message(attempt: int, rework_feedback: dict[str, Any] | None) -> str:
        parts = [
            f"[사업성 검토 시도] {attempt}",
            "\n[사업 아이디어 명세]",
            json.dumps(idea_spec, ensure_ascii=False, indent=2),
            "\n[Team 2 시장 분석 핵심 수치]",
            json.dumps(market_structured, ensure_ascii=False, indent=2),
        ]
        if market_content:
            parts.append("\n[Team 2 시장 분석 본문 발췌]")
            parts.append(market_content[:3000])
        if rework_feedback:
            parts += [
                "\n[직전 검증 반려 사유]",
                json.dumps(rework_feedback, ensure_ascii=False, indent=2),
            ]
        parts.append(
            "\n위 자료를 바탕으로 사업성 검토 보고서(10개 섹션)와 구조화 JSON을 출력하세요."
        )
        return "\n".join(parts)

    result = await run_with_validation(
        db,
        session,
        producer=producer,
        validator=validator,
        build_producer_message=build_message,
        states_producer=(
            SessionState.TEAM3_FEASIBILITY,
            SessionState.TEAM3_VALIDATION,
            SessionState.TEAM3_REWORK,
        ),
        success_state=SessionState.TEAM3_COMPLETE,
    )

    if not result.accepted:
        await transition(
            db,
            session,
            SessionState.ABORTED,
            payload={
                "reason": "team3_max_rework_exhausted",
                "best_score": result.best_score,
                "best_output_id": result.best_output_id,
            },
        )
        await persist_and_publish(
            db,
            event=Event(
                type="session_aborted",
                session_id=session.id,
                payload={
                    "reason": "team3_max_rework_exhausted",
                    "best_score": result.best_score,
                    "best_output_id": result.best_output_id,
                    "last_validation": result.last_validation,
                },
            ),
        )
    return result.accepted


# ---------------------------------------------------------------------------
# Team 4 (Phase 5) — strategy debate + final validation
# ---------------------------------------------------------------------------


async def run_team4_pipeline(
    db: AsyncSession,
    session: Session,
) -> bool:
    """Run up to 3 debate attempts, each with up to 5 rounds.

    Each debate produces a winner which is then checked by Team 4-4 final
    validator. If validation fails, a new debate is kicked off. After 3
    failures the session is aborted with the best-scoring winner preserved.
    """
    settings = get_settings()
    max_attempts = settings.max_rework_attempts

    idea = await _latest_idea_spec(db, session.id)
    idea_spec = idea.spec if idea else {}
    _, market_structured = await _latest_output_content(
        db, session.id, "Team2_Market"
    )
    _, feasibility_structured = await _latest_output_content(
        db, session.id, "Team3_Feasibility"
    )

    final_validator = Team4FinalValidatorAgent()

    best_score = -1
    best_output_id: str | None = None
    best_agent: str | None = None
    last_validation: dict[str, Any] = {}

    for attempt in range(1, max_attempts + 1):
        try:
            await ensure_within_budget(db, session)
        except CostLimitExceeded:
            return False

        await transition(db, session, SessionState.TEAM4_DEBATE)

        try:
            debate_result = await run_debate(
                db,
                session,
                debate_attempt=attempt,
                idea_spec=idea_spec,
                market_structured=market_structured,
                feasibility_structured=feasibility_structured,
            )
        except DebateScoringError as exc:
            logger.error(
                "team4.debate_scoring_error",
                session_id=session.id,
                attempt=attempt,
                error=str(exc),
            )
            await transition(
                db,
                session,
                SessionState.ABORTED,
                payload={"reason": "team4_scoring_failed", "error": str(exc)},
            )
            await persist_and_publish(
                db,
                event=Event(
                    type="session_aborted",
                    session_id=session.id,
                    payload={"reason": "team4_scoring_failed", "error": str(exc)},
                ),
            )
            return False

        if debate_result.winner_score > best_score:
            best_score = debate_result.winner_score
            best_output_id = debate_result.winner_output_id
            best_agent = debate_result.winner_agent

        # Final validation
        await transition(db, session, SessionState.TEAM4_VALIDATION)
        await persist_and_publish(
            db,
            event=Event(
                type="agent_started",
                session_id=session.id,
                payload={
                    "agent": final_validator.name,
                    "attempt": attempt,
                    "winner": debate_result.winner_agent,
                    "winner_score": debate_result.winner_score,
                },
            ),
        )

        winner_content, winner_structured = await _latest_output_content(
            db, session.id, debate_result.winner_agent
        )
        validator_output = await final_validator.run(
            AgentInput(
                user_message=(
                    f"[채택 전략: {debate_result.winner_agent} · 토론 점수 {debate_result.winner_score}/100]\n\n"
                    + winner_content[:6000]
                ),
                locale=session.locale,
                # ``scenario`` is a MOCK-ONLY fixture selector.
                # Real api/bridge backends ignore it; the LLM's JSON
                # ``passed`` field drives the branching below.
                variables={"scenario": "pass"},
            )
        )
        validator_row = AgentOutputModel(
            session_id=session.id,
            agent_name=final_validator.name,
            attempt=attempt,
            model=final_validator.model,
            content_md=validator_output.content,
            structured=validator_output.structured,
            references=[],
            input_tokens=validator_output.usage.input_tokens,
            output_tokens=validator_output.usage.output_tokens,
            cost_usd=float(validator_output.usage.cost_usd),
            duration_sec=float(validator_output.usage.duration_sec),
            raw_response=validator_output.raw_response,
        )
        db.add(validator_row)
        session.total_input_tokens += validator_output.usage.input_tokens
        session.total_output_tokens += validator_output.usage.output_tokens
        session.total_cost_usd = float(session.total_cost_usd) + float(
            validator_output.usage.cost_usd
        )

        validation_data = validator_output.structured
        last_validation = validation_data
        db.add(
            Validation(
                session_id=session.id,
                target_agent=debate_result.winner_agent,
                target_attempt=attempt,
                validator_name=final_validator.name,
                total_score=int(validation_data.get("total_score", 0)),
                passed=bool(validation_data.get("passed", False)),
                section_scores=validation_data.get("section_scores") or {},
                critical_issues=validation_data.get("critical_issues") or [],
                minor_issues=validation_data.get("minor_issues") or [],
                must_fix_top3=validation_data.get("must_fix_top3") or [],
                rework_guide=validation_data.get("rework_guide") or None,
            )
        )
        await persist_and_publish(
            db,
            event=Event(
                type="validation_result",
                session_id=session.id,
                payload={
                    "target_agent": debate_result.winner_agent,
                    "attempt": attempt,
                    "total_score": int(validation_data.get("total_score", 0)),
                    "passed": bool(validation_data.get("passed", False)),
                },
            ),
        )

        if bool(validation_data.get("passed", False)):
            await transition(db, session, SessionState.TEAM4_COMPLETE)
            return True

        # rejected — rework or abort
        if attempt < max_attempts:
            await transition(db, session, SessionState.TEAM4_REWORK)
            await persist_and_publish(
                db,
                event=Event(
                    type="rework_required",
                    session_id=session.id,
                    payload={
                        "target_agent": debate_result.winner_agent,
                        "attempt": attempt,
                        "must_fix_top3": validation_data.get("must_fix_top3", []),
                    },
                ),
            )

    # 3 attempts exhausted — abort with best winner preserved
    await transition(
        db,
        session,
        SessionState.ABORTED,
        payload={
            "reason": "team4_max_rework_exhausted",
            "best_agent": best_agent,
            "best_score": best_score,
            "best_output_id": best_output_id,
        },
    )
    await persist_and_publish(
        db,
        event=Event(
            type="session_aborted",
            session_id=session.id,
            payload={
                "reason": "team4_max_rework_exhausted",
                "best_agent": best_agent,
                "best_score": best_score,
                "best_output_id": best_output_id,
                "last_validation": last_validation,
            },
        ),
    )
    return False


# ---------------------------------------------------------------------------
# Team 5 (Phase 6) — final integrated report, no validator stage
# ---------------------------------------------------------------------------


async def run_team5_pipeline(
    db: AsyncSession,
    session: Session,
) -> bool:
    """Synthesize Team 1~4 outputs into a single Markdown business execution
    report. No validator — Team 5 is the terminal producer.

    Returns True on success, False on scoring error (session transitions
    to FAILED via the exception handler in the caller).
    """
    idea = await _latest_idea_spec(db, session.id)
    idea_spec = idea.spec if idea else {}
    market_content, market_structured = await _latest_output_content(
        db, session.id, "Team2_Market"
    )
    _, feasibility_structured = await _latest_output_content(
        db, session.id, "Team3_Feasibility"
    )

    # Team 4 winner — find the most recent Validation row with passed=True
    # for a Team4_* strategy agent.
    winner_agent = "Team4_2_Disruptive"  # safe default for mock
    winner_content = ""
    stmt = (
        select(Validation)
        .where(
            Validation.session_id == session.id,
            Validation.validator_name == "Team4_4_FinalValidator",
            Validation.passed == True,  # noqa: E712 — SQLAlchemy expression
        )
        .order_by(Validation.created_at.desc())
        .limit(1)
    )
    res = await db.execute(stmt)
    row = res.scalar_one_or_none()
    if row:
        winner_agent = row.target_agent
        winner_content, _ = await _latest_output_content(
            db, session.id, winner_agent
        )

    try:
        await ensure_within_budget(db, session)
    except CostLimitExceeded:
        return False

    # advance_session pre-transitions to TEAM5_REPORTING before scheduling
    # this background task, so only transition if we were somehow invoked
    # directly (e.g., tests). Skipping avoids a spurious state_noop event
    # (M-P7-1).
    if session.state != SessionState.TEAM5_REPORTING.value:
        await transition(db, session, SessionState.TEAM5_REPORTING)

    agent = Team5ReporterAgent()
    await persist_and_publish(
        db,
        event=Event(
            type="agent_started",
            session_id=session.id,
            payload={"agent": agent.name, "winner_strategy": winner_agent},
        ),
    )

    user_message = (
        f"[아이디어 명세]\n{json.dumps(idea_spec, ensure_ascii=False, indent=2)}\n\n"
        f"[Team 2 시장 분석 요약]\n{json.dumps(market_structured, ensure_ascii=False, indent=2)[:3000]}\n\n"
        f"[Team 2 시장 분석 본문]\n{market_content[:3000]}\n\n"
        f"[Team 3 사업성 핵심]\n{json.dumps(feasibility_structured, ensure_ascii=False, indent=2)[:3000]}\n\n"
        f"[Team 4 채택 전략: {winner_agent}]\n{winner_content[:4000]}\n\n"
        f"위 자료를 바탕으로 Part 0~9 통합 보고서를 Markdown으로 작성하세요."
    )

    from strategy_forge.agents.base import AgentInput

    output = await agent.run(
        AgentInput(
            user_message=user_message,
            locale=session.locale,
            variables={"scenario": "default"},
        )
    )
    row_out = AgentOutputModel(
        session_id=session.id,
        agent_name=agent.name,
        attempt=1,
        model=agent.model,
        content_md=output.content,
        structured=output.structured,
        references=[],
        input_tokens=output.usage.input_tokens,
        output_tokens=output.usage.output_tokens,
        cost_usd=float(output.usage.cost_usd),
        duration_sec=float(output.usage.duration_sec),
        raw_response=output.raw_response,
    )
    db.add(row_out)
    session.total_input_tokens += output.usage.input_tokens
    session.total_output_tokens += output.usage.output_tokens
    session.total_cost_usd = float(session.total_cost_usd) + float(
        output.usage.cost_usd
    )
    await db.flush()

    await persist_and_publish(
        db,
        event=Event(
            type="agent_completed",
            session_id=session.id,
            payload={
                "agent": agent.name,
                "output_id": row_out.id,
                "markdown_length": output.structured.get("markdown_length", 0),
                "part_count": output.structured.get("part_count", 0),
            },
        ),
    )

    await transition(db, session, SessionState.COMPLETED)
    await persist_and_publish(
        db,
        event=Event(
            type="session_completed",
            session_id=session.id,
            payload={
                "report_output_id": row_out.id,
                "total_cost_usd": float(session.total_cost_usd),
            },
        ),
    )
    return True
