"""Session endpoints (Phase 2 — Team 1 intake, Phase 3 — Team 2 pipeline)."""
from __future__ import annotations

import uuid
from typing import Any, Literal

from pydantic import BaseModel

from strategy_forge.events.bus import persist_and_publish
from strategy_forge.events.types import Event

from fastapi import APIRouter, BackgroundTasks, Cookie, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.db.session import get_session as get_db
from strategy_forge.db.session import sessionmaker
from strategy_forge.logging_setup import get_logger
from strategy_forge.models.session import (
    AgentOutput,
    DebateRound,
    IdeaSpec,
    Session,
    Validation,
)
from strategy_forge.orchestrator.runner import (
    run_team1_once,
    run_team2_pipeline,
    run_team3_pipeline,
    run_team4_pipeline,
    run_team5_pipeline,
)
from strategy_forge.reports.financial_xlsx import build_financial_workbook
from strategy_forge.schemas.session import (
    AgentCostBreakdown,
    AgentOutputDetail,
    AgentOutputSummary,
    AnswerSubmitRequest,
    CostSummary,
    DebateRoundSummary,
    IdeaSubmitRequest,
    SessionCreateRequest,
    SessionCreateResponse,
    SessionDetailResponse,
    Team1Status,
    ValidationSummary,
)
from strategy_forge.state import SessionState

logger = get_logger(__name__)

router = APIRouter(prefix="/sessions", tags=["sessions"])

ANON_COOKIE = "sf_anon_id"


def _anon_id(cookie_val: str | None, response: Response) -> str:
    if cookie_val:
        return cookie_val
    new_id = str(uuid.uuid4())
    response.set_cookie(
        key=ANON_COOKIE,
        value=new_id,
        httponly=True,
        samesite="lax",
        max_age=60 * 60 * 24 * 365,
    )
    return new_id


async def _load_session(db: AsyncSession, session_id: str, anon_user_id: str) -> Session:
    res = await db.execute(select(Session).where(Session.id == session_id))
    session = res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="session not found")
    if session.anon_user_id != anon_user_id:
        raise HTTPException(status_code=403, detail="forbidden")
    return session


async def _latest_idea_spec(db: AsyncSession, session_id: str) -> IdeaSpec | None:
    res = await db.execute(
        select(IdeaSpec)
        .where(IdeaSpec.session_id == session_id)
        .order_by(IdeaSpec.created_at.desc())
        .limit(1)
    )
    return res.scalar_one_or_none()


async def _list_outputs(db: AsyncSession, session_id: str) -> list[AgentOutput]:
    res = await db.execute(
        select(AgentOutput)
        .where(AgentOutput.session_id == session_id)
        .order_by(AgentOutput.created_at.asc())
    )
    return list(res.scalars())


async def _list_validations(db: AsyncSession, session_id: str) -> list[Validation]:
    res = await db.execute(
        select(Validation)
        .where(Validation.session_id == session_id)
        .order_by(Validation.created_at.asc())
    )
    return list(res.scalars())


async def _list_debate_rounds(db: AsyncSession, session_id: str) -> list[DebateRound]:
    res = await db.execute(
        select(DebateRound)
        .where(DebateRound.session_id == session_id)
        .order_by(DebateRound.created_at.asc())
    )
    return list(res.scalars())


def _team1_status_from_idea(idea: IdeaSpec | None) -> Team1Status | None:
    if not idea:
        return None
    return Team1Status(
        status=idea.status,  # type: ignore[arg-type]
        attempt=idea.attempt,
        questions=list(idea.questions or []),
        missing_items=[],
        idea_spec=idea.spec if idea.status == "complete" else None,
        partial_spec=idea.spec if idea.status == "need_more_info" else None,
    )


async def _build_detail(db: AsyncSession, session: Session) -> SessionDetailResponse:
    idea = await _latest_idea_spec(db, session.id)
    outputs = await _list_outputs(db, session.id)
    validations = await _list_validations(db, session.id)
    debate_rounds = await _list_debate_rounds(db, session.id)
    return SessionDetailResponse(
        id=session.id,
        anon_user_id=session.anon_user_id,
        locale=session.locale,
        state=session.state,
        created_at=session.created_at,
        updated_at=session.updated_at,
        total_input_tokens=session.total_input_tokens,
        total_output_tokens=session.total_output_tokens,
        total_cost_usd=float(session.total_cost_usd),
        team1=_team1_status_from_idea(idea),
        outputs=[
            AgentOutputSummary(
                id=o.id,
                agent_name=o.agent_name,
                attempt=o.attempt,
                model=o.model,
                input_tokens=o.input_tokens,
                output_tokens=o.output_tokens,
                cost_usd=float(o.cost_usd),
                duration_sec=float(o.duration_sec),
                created_at=o.created_at,
            )
            for o in outputs
        ],
        validations=[
            ValidationSummary(
                id=v.id,
                target_agent=v.target_agent,
                target_attempt=v.target_attempt,
                validator_name=v.validator_name,
                total_score=v.total_score,
                passed=v.passed,
                section_scores=v.section_scores or {},
                critical_issues=v.critical_issues or [],
                minor_issues=v.minor_issues or [],
                must_fix_top3=v.must_fix_top3 or [],
                rework_guide=v.rework_guide,
                created_at=v.created_at,
            )
            for v in validations
        ],
        debate_rounds=[
            DebateRoundSummary(
                id=r.id,
                debate_attempt=r.debate_attempt,
                round_num=r.round_num,
                team_scores={k: int(v) for k, v in (r.team_scores or {}).items()},
                strategies=r.strategies or {},
                log_md=r.log_md,
                created_at=r.created_at,
            )
            for r in debate_rounds
        ],
    )


# ---------------------------------------------------------------------------
# Background worker — Team 2 pipeline
# ---------------------------------------------------------------------------


async def _mark_session_failed(session_id: str, *, phase: str, error: str) -> None:
    """Best-effort transition to FAILED after a pipeline crash.

    Opens a fresh DB session so a previous rollback does not poison our write.
    Emits a ``session_aborted`` event so SSE clients escape the intermediate
    state they last saw.
    """
    from strategy_forge.events.bus import persist_and_publish
    from strategy_forge.events.types import Event

    try:
        async with sessionmaker() as db:
            res = await db.execute(select(Session).where(Session.id == session_id))
            session = res.scalar_one_or_none()
            if not session:
                return
            if session.state in (
                SessionState.COMPLETED.value,
                SessionState.ABORTED.value,
                SessionState.FAILED.value,
            ):
                return
            # If the user rewound the session to a ``*_COMPLETE`` state while
            # this background pipeline was mid-flight, preserve that state —
            # the pipeline's invalid ``transition()`` is *expected* here, not
            # a real failure. The user's rewind target must survive.
            if session.state in _COMPLETE_STATES:
                logger.info(
                    "background_aborted_by_rewind",
                    session_id=session_id,
                    phase=phase,
                    current_state=session.state,
                )
                return
            session.state = SessionState.FAILED.value
            # Explicit flush: make the state change durable before publishing
            # the event, independent of session-factory autoflush config.
            await db.flush()
            await persist_and_publish(
                db,
                event=Event(
                    type="session_aborted",
                    session_id=session.id,
                    payload={
                        "reason": f"{phase}_background_failed",
                        "error": error[:500],
                    },
                ),
            )
            await db.commit()
    except Exception:
        # Don't mask the original failure. This is best-effort recovery.
        logger.exception(
            "mark_session_failed_failed", session_id=session_id, phase=phase
        )


# States that indicate a pipeline is currently executing. Used to reject
# duplicate /advance calls (H-3) and concurrent background launches.
IN_PROGRESS_STATES: frozenset[str] = frozenset(
    {
        SessionState.TEAM1_INTAKE.value,
        SessionState.TEAM2_ANALYSIS.value,
        SessionState.TEAM2_VALIDATION.value,
        SessionState.TEAM2_REWORK.value,
        SessionState.TEAM3_FEASIBILITY.value,
        SessionState.TEAM3_VALIDATION.value,
        SessionState.TEAM3_REWORK.value,
        SessionState.TEAM4_DEBATE.value,
        SessionState.TEAM4_VALIDATION.value,
        SessionState.TEAM4_REWORK.value,
        SessionState.TEAM5_REPORTING.value,
    }
)


async def _run_pipeline_safely(
    session_id: str,
    phase: str,
    pipeline,  # callable(db, session) -> Awaitable[bool]
) -> None:
    """Shared wrapper for Team 2/3/4 background tasks.

    Guarantees that any uncaught exception results in a FAILED session +
    session_aborted SSE event, so clients are never stuck on an intermediate
    state.
    """
    async with sessionmaker() as db:
        try:
            res = await db.execute(select(Session).where(Session.id == session_id))
            session = res.scalar_one_or_none()
            if not session:
                return
            await pipeline(db, session)
            await db.commit()
            return
        except Exception as exc:
            # Log with a stable event name + phase as a discrete field
            # for structlog aggregation.
            logger.exception(
                "background_failed", phase=phase, session_id=session_id
            )
            await db.rollback()
            await _mark_session_failed(
                session_id, phase=phase, error=repr(exc)
            )


async def _run_team2_in_background(session_id: str) -> None:
    await _run_pipeline_safely(session_id, "team2", run_team2_pipeline)


async def _run_team3_in_background(session_id: str) -> None:
    await _run_pipeline_safely(session_id, "team3", run_team3_pipeline)


async def _run_team4_in_background(session_id: str) -> None:
    await _run_pipeline_safely(session_id, "team4", run_team4_pipeline)


async def _run_team5_in_background(session_id: str) -> None:
    await _run_pipeline_safely(session_id, "team5", run_team5_pipeline)


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.post("", response_model=SessionCreateResponse)
async def create_session(
    payload: SessionCreateRequest,
    response: Response,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionCreateResponse:
    anon_id = _anon_id(sf_anon_id, response)
    session = Session(
        anon_user_id=anon_id,
        locale=payload.locale,
        state=SessionState.INITIATED.value,
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)
    return SessionCreateResponse(
        session_id=session.id,
        anon_user_id=anon_id,
        locale=session.locale,
        state=session.state,
    )


@router.get("/{session_id}", response_model=SessionDetailResponse)
async def get_session_detail(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)
    return await _build_detail(db, session)


@router.get("/{session_id}/outputs/{output_id}", response_model=AgentOutputDetail)
async def get_output_detail(
    session_id: str,
    output_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> AgentOutputDetail:
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)
    res = await db.execute(
        select(AgentOutput).where(
            AgentOutput.id == output_id, AgentOutput.session_id == session.id
        )
    )
    o = res.scalar_one_or_none()
    if not o:
        raise HTTPException(status_code=404, detail="output not found")
    return AgentOutputDetail(
        id=o.id,
        agent_name=o.agent_name,
        attempt=o.attempt,
        model=o.model,
        input_tokens=o.input_tokens,
        output_tokens=o.output_tokens,
        cost_usd=float(o.cost_usd),
        duration_sec=float(o.duration_sec),
        created_at=o.created_at,
        content_md=o.content_md,
        structured=o.structured or {},
        references=o.references or [],
    )


@router.post("/{session_id}/idea", response_model=SessionDetailResponse)
async def submit_idea(
    session_id: str,
    payload: IdeaSubmitRequest,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    if session.state not in (SessionState.INITIATED.value, SessionState.TEAM1_AWAITING_USER.value):
        raise HTTPException(
            status_code=409, detail=f"cannot submit idea in state {session.state}"
        )

    idea_dict: dict[str, Any] = payload.idea.model_dump(exclude_none=True)
    await run_team1_once(db, session, idea_input=idea_dict)
    await db.commit()
    await db.refresh(session)
    return await _build_detail(db, session)


@router.post("/{session_id}/answers", response_model=SessionDetailResponse)
async def submit_answers(
    session_id: str,
    payload: AnswerSubmitRequest,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    if session.state != SessionState.TEAM1_AWAITING_USER.value:
        raise HTTPException(
            status_code=409,
            detail=f"answers accepted only in team1_awaiting_user (got {session.state})",
        )

    await run_team1_once(db, session, new_answers=payload.answers)
    await db.commit()
    await db.refresh(session)
    return await _build_detail(db, session)


class RewindRequest(BaseModel):
    """Body for POST /sessions/{id}/rewind."""

    target: Literal[
        "team1_complete",
        "team2_complete",
        "team3_complete",
        "team4_complete",
    ]


# Ordering used to decide whether a rewind goes backwards (allowed) or
# forwards (forbidden — use /advance instead).
_STATE_ORDER: dict[str, int] = {
    SessionState.INITIATED.value: 0,
    SessionState.TEAM1_INTAKE.value: 1,
    SessionState.TEAM1_AWAITING_USER.value: 1,
    SessionState.TEAM1_COMPLETE.value: 2,
    SessionState.TEAM2_ANALYSIS.value: 3,
    SessionState.TEAM2_VALIDATION.value: 3,
    SessionState.TEAM2_REWORK.value: 3,
    SessionState.TEAM2_COMPLETE.value: 4,
    SessionState.TEAM3_FEASIBILITY.value: 5,
    SessionState.TEAM3_VALIDATION.value: 5,
    SessionState.TEAM3_REWORK.value: 5,
    SessionState.TEAM3_COMPLETE.value: 6,
    SessionState.TEAM4_DEBATE.value: 7,
    SessionState.TEAM4_VALIDATION.value: 7,
    SessionState.TEAM4_REWORK.value: 7,
    SessionState.TEAM4_COMPLETE.value: 8,
    SessionState.TEAM5_REPORTING.value: 9,
    SessionState.COMPLETED.value: 10,
    SessionState.ABORTED.value: -1,
    SessionState.FAILED.value: -1,
}


@router.post("/{session_id}/rewind", response_model=SessionDetailResponse)
async def rewind_session(
    session_id: str,
    payload: RewindRequest,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    """Jump the session state back to a previously-completed team phase.

    Rules:
    * Target must be *earlier* than the current state (rewind, not skip-forward).
    * Session must NOT be in an in-progress state (reject with 409 — the
      background task owns the state; user must wait or abort first).
    * Target team must actually have a completed output recorded (otherwise
      there's nothing to rewind *to*).
    * State transition is recorded in ``session_events`` with
      ``reason="rewind"`` for audit.

    After rewinding, prior downstream outputs remain in the DB as audit
    history; the user can click "advance" to re-run from the target phase.
    """
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    # NOTE: Allow rewind during IN_PROGRESS states so users can escape stuck
    # pipelines. The orphaned background task will hit ``_mark_session_failed``
    # on its next invalid ``transition()``; that helper now preserves a rewound
    # ``*_COMPLETE`` state and only logs, so the user's rewind target survives.

    current_rank = _STATE_ORDER.get(session.state, -99)
    target_rank = _STATE_ORDER.get(payload.target, -99)
    if target_rank < 0 or current_rank < 0:
        raise HTTPException(
            status_code=422,
            detail=f"cannot rewind from '{session.state}' to '{payload.target}'",
        )
    if target_rank >= current_rank:
        raise HTTPException(
            status_code=422,
            detail=(
                f"target '{payload.target}' is not earlier than current "
                f"state '{session.state}' — use /advance to move forward"
            ),
        )

    # Verify the target phase actually has a completed artifact to return to.
    agent_for_target = {
        "team1_complete": None,  # idea_spec always exists if we passed Team 1
        "team2_complete": "Team2_Market",
        "team3_complete": "Team3_Feasibility",
        "team4_complete": "Team4_4_FinalValidator",
    }.get(payload.target)
    if agent_for_target is not None:
        res = await db.execute(
            select(AgentOutput)
            .where(
                AgentOutput.session_id == session.id,
                AgentOutput.agent_name == agent_for_target,
            )
            .limit(1)
        )
        if res.scalar_one_or_none() is None:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"no '{agent_for_target}' output recorded — cannot "
                    f"rewind to '{payload.target}'"
                ),
            )

    previous = session.state
    session.state = payload.target
    await db.flush()
    await persist_and_publish(
        db,
        event=Event(
            type="state_changed",
            session_id=session.id,
            payload={
                "from": previous,
                "to": payload.target,
                "reason": "rewind",
            },
        ),
    )
    await db.commit()
    await db.refresh(session)
    return await _build_detail(db, session)


@router.get("/{session_id}/cost", response_model=CostSummary)
async def get_cost_summary(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> CostSummary:
    """Aggregate per-agent token and cost usage for the session."""
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    from collections import defaultdict

    from strategy_forge.config import get_settings

    outputs = await _list_outputs(db, session.id)
    by: dict[str, dict[str, float]] = defaultdict(
        lambda: {"calls": 0, "in": 0, "out": 0, "cost": 0.0}
    )
    for o in outputs:
        row = by[o.agent_name]
        row["calls"] += 1
        row["in"] += o.input_tokens
        row["out"] += o.output_tokens
        row["cost"] += float(o.cost_usd)

    breakdown = [
        AgentCostBreakdown(
            agent_name=name,
            calls=int(stats["calls"]),
            input_tokens=int(stats["in"]),
            output_tokens=int(stats["out"]),
            cost_usd=round(stats["cost"], 6),
        )
        for name, stats in sorted(
            by.items(), key=lambda kv: kv[1]["cost"], reverse=True
        )
    ]

    limit = float(get_settings().session_cost_limit_usd)
    total = float(session.total_cost_usd)
    return CostSummary(
        total_cost_usd=total,
        limit_usd=limit,
        usage_pct=round((total / limit * 100.0) if limit else 0.0, 2),
        total_input_tokens=session.total_input_tokens,
        total_output_tokens=session.total_output_tokens,
        by_agent=breakdown,
    )


@router.delete("/{session_id}", status_code=204)
async def delete_session(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """Delete a session and all its related rows (cascade)."""
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)
    await db.delete(session)
    await db.commit()
    return Response(status_code=204)


class RecoveryRequest(BaseModel):
    """Body for POST /sessions/{id}/recover."""

    action: Literal["manual_approve", "restart", "redesign"]


@router.post("/{session_id}/recover", response_model=SessionDetailResponse)
async def recover_session(
    session_id: str,
    payload: RecoveryRequest,
    background: BackgroundTasks,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    """Recovery options after an ``ABORTED`` or ``FAILED`` session.

    - ``manual_approve``: force the last failed stage to pass and continue
      the pipeline. Applicable only when aborted with a best-score artifact.
    - ``restart``: re-run the failed phase from scratch (same phase).
    - ``redesign``: wipe state back to TEAM1_AWAITING_USER (re-intake).
    """
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    if session.state not in (
        SessionState.ABORTED.value,
        SessionState.FAILED.value,
    ):
        raise HTTPException(
            status_code=409,
            detail=f"recover only valid for aborted/failed (got {session.state})",
        )


    if payload.action == "manual_approve":
        # Reopen to the next stage by transitioning to the appropriate
        # *_COMPLETE state, then the client can call /advance.
        # We need to pick the best target from the last completed phase.
        # Simplest heuristic: look at the last non-rework in-progress state
        # before the abort, captured in the session_events history.
        target_state = _infer_manual_approve_target(session)
        if target_state is None:
            raise HTTPException(
                status_code=422,
                detail="no resumable state — use restart or redesign instead",
            )
        # Allow an explicit ABORTED → <in-progress> transition even though
        # ABORTED is terminal in ALLOWED_TRANSITIONS.
        session.state = target_state.value
        await persist_and_publish(
            db,
            event=Event(
                type="state_changed",
                session_id=session.id,
                payload={
                    "from": SessionState.ABORTED.value,
                    "to": target_state.value,
                    "reason": "manual_approve",
                },
            ),
        )
        await db.commit()
        await db.refresh(session)
        return await _build_detail(db, session)

    if payload.action == "restart":
        # Reset to the previous *_COMPLETE state so /advance can re-run.
        previous = await _previous_complete_state(db, session.id)
        if previous is None:
            raise HTTPException(
                status_code=422,
                detail="no previous completed phase to restart from",
            )
        session.state = previous.value
        await persist_and_publish(
            db,
            event=Event(
                type="state_changed",
                session_id=session.id,
                payload={
                    "from": SessionState.ABORTED.value,
                    "to": previous.value,
                    "reason": "restart",
                },
            ),
        )
        await db.commit()
        await db.refresh(session)
        return await _build_detail(db, session)

    if payload.action == "redesign":
        session.state = SessionState.TEAM1_AWAITING_USER.value
        await persist_and_publish(
            db,
            event=Event(
                type="state_changed",
                session_id=session.id,
                payload={
                    "from": SessionState.ABORTED.value,
                    "to": SessionState.TEAM1_AWAITING_USER.value,
                    "reason": "redesign",
                },
            ),
        )
        await db.commit()
        await db.refresh(session)
        return await _build_detail(db, session)

    # Unreachable due to Literal validation, but mypy wants it.
    raise HTTPException(status_code=400, detail="unknown action")


def _infer_manual_approve_target(session: Session) -> SessionState | None:
    """Map ABORTED → next logical in-progress state based on the most recent
    pipeline phase. Uses a simple heuristic: check session_events metadata.

    For simplicity, we use the Phase-6 convention: the abort reason payload
    encodes which team failed, and we mark that team's *_COMPLETE state so
    the user can manually continue.
    """
    # Session.metadata isn't heavily used — look at events would be ideal
    # but that requires an extra query. Keep it simple: for Phase 7 MVP,
    # we only support manual_approve when state is ABORTED and we optimistically
    # mark the last rework phase as complete.
    # We don't have the abort reason in-hand here; return None to force
    # the caller to use restart instead. This keeps the manual_approve
    # path conservative for Phase 7.
    return None


_COMPLETE_STATES: frozenset[str] = frozenset(
    {
        SessionState.TEAM1_COMPLETE.value,
        SessionState.TEAM2_COMPLETE.value,
        SessionState.TEAM3_COMPLETE.value,
        SessionState.TEAM4_COMPLETE.value,
    }
)


async def _previous_complete_state(
    db: AsyncSession, session_id: str
) -> SessionState | None:
    """Find the most recent ``*_COMPLETE`` state the session passed through.

    Reads ``session_events`` in reverse and picks the latest ``state_changed``
    event whose ``payload["to"]`` is a terminal ``*_COMPLETE`` state. This
    lets ``recover`` return the user to the correct phase instead of
    forcing a full re-run from TEAM1_COMPLETE (H-P7-2).
    """
    from strategy_forge.models.session import SessionEvent

    stmt = (
        select(SessionEvent)
        .where(
            SessionEvent.session_id == session_id,
            SessionEvent.event_type == "state_changed",
        )
        .order_by(SessionEvent.id.desc())
    )
    res = await db.execute(stmt)
    for row in res.scalars():
        payload = row.payload or {}
        target = str(payload.get("to", ""))
        if target in _COMPLETE_STATES:
            try:
                return SessionState(target)
            except ValueError:
                continue
    return None


@router.post("/{session_id}/advance", response_model=SessionDetailResponse)
async def advance_session(
    session_id: str,
    background: BackgroundTasks,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> SessionDetailResponse:
    """Trigger the next phase in the pipeline.

    Phase 3: Team 1 complete → Team 2 market analysis (in the background).

    **Concurrency guard**: if the session is already in an in-progress state
    (TEAM2_*, TEAM3_*, TEAM4_*), reject the call with 409 so duplicate
    background tasks cannot be launched (H-3).
    """
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    if session.state in IN_PROGRESS_STATES:
        raise HTTPException(
            status_code=409,
            detail=f"pipeline already in progress (state={session.state})",
        )

    # Only allow advance from a *_COMPLETE state. We transition to the next
    # in-progress state BEFORE returning the response so a concurrent
    # /advance that loads the session after our commit sees the updated
    # state and is rejected by the guard above.
    if session.state == SessionState.TEAM1_COMPLETE.value:
        from strategy_forge.orchestrator.runner import transition

        await transition(db, session, SessionState.TEAM2_ANALYSIS)
        await db.commit()
        background.add_task(_run_team2_in_background, session.id)
        return await _build_detail(db, session)

    if session.state == SessionState.TEAM2_COMPLETE.value:
        from strategy_forge.orchestrator.runner import transition

        await transition(db, session, SessionState.TEAM3_FEASIBILITY)
        await db.commit()
        background.add_task(_run_team3_in_background, session.id)
        return await _build_detail(db, session)

    if session.state == SessionState.TEAM3_COMPLETE.value:
        from strategy_forge.orchestrator.runner import transition

        await transition(db, session, SessionState.TEAM4_DEBATE)
        await db.commit()
        background.add_task(_run_team4_in_background, session.id)
        return await _build_detail(db, session)

    if session.state == SessionState.TEAM4_COMPLETE.value:
        from strategy_forge.orchestrator.runner import transition

        await transition(db, session, SessionState.TEAM5_REPORTING)
        await db.commit()
        background.add_task(_run_team5_in_background, session.id)
        return await _build_detail(db, session)

    raise HTTPException(
        status_code=409, detail=f"cannot advance from state {session.state}"
    )


@router.get("/{session_id}/financial.xlsx")
async def download_financial_xlsx(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    session = await _load_session(db, session_id, sf_anon_id)

    # Find the latest accepted Team 3 output.
    res = await db.execute(
        select(AgentOutput)
        .where(
            AgentOutput.session_id == session.id,
            AgentOutput.agent_name == "Team3_Feasibility",
        )
        .order_by(AgentOutput.attempt.desc())
        .limit(1)
    )
    output = res.scalar_one_or_none()
    if not output or not output.structured:
        raise HTTPException(
            status_code=404,
            detail="no accepted Team 3 output available for this session",
        )

    xlsx_bytes = build_financial_workbook(output.structured, session_id=session.id)
    filename = f"strategy-forge-financial-{session.id[:8]}.xlsx"
    return StreamingResponse(
        iter([xlsx_bytes]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
