"""Session cost guard — enforces per-session USD hard cap.

Called before every LLM invocation inside the orchestrator. If the
session's cumulative ``total_cost_usd`` has exceeded
``settings.session_cost_limit_usd``, the session is transitioned to
``ABORTED`` with a ``session_aborted`` event so the client can surface
a clear explanation.
"""
from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.config import get_settings
from strategy_forge.events.bus import persist_and_publish
from strategy_forge.events.types import Event
from strategy_forge.logging_setup import get_logger
from strategy_forge.models.session import Session
from strategy_forge.state import ALLOWED_TRANSITIONS, SessionState

logger = get_logger(__name__)


class CostLimitExceeded(RuntimeError):
    """Raised when the session cumulative cost crosses the configured cap."""


async def ensure_within_budget(db: AsyncSession, session: Session) -> None:
    """Abort the session if its cumulative cost exceeds the limit.

    Raises :class:`CostLimitExceeded` after publishing the abort event so
    the caller can short-circuit the pipeline immediately.
    """
    limit = float(get_settings().session_cost_limit_usd)
    current = float(session.total_cost_usd)
    if current < limit:
        return

    current_state = SessionState(session.state)
    target = SessionState.ABORTED

    # Race short-circuit: if a prior call already marked the session aborted,
    # do not re-publish the same event. Just raise so the caller stops.
    if current_state == target:
        logger.info(
            "cost_limit_already_aborted",
            session_id=session.id,
            total_cost_usd=current,
        )
        raise CostLimitExceeded(
            f"session cost ${current:.4f} exceeded limit ${limit:.2f} (already aborted)"
        )

    # Transition to ABORTED if the state machine allows it. If not, we still
    # raise so the caller stops making LLM calls.
    if target in ALLOWED_TRANSITIONS.get(current_state, set()):
        session.state = target.value
        # Explicit flush: make the ABORTED state durable before publishing
        # the event so a publish failure cannot discard the state change via
        # the caller's rollback (H-P7-1).
        await db.flush()

    logger.warning(
        "cost_limit_exceeded",
        session_id=session.id,
        total_cost_usd=current,
        limit=limit,
        from_state=current_state.value,
    )
    await persist_and_publish(
        db,
        event=Event(
            type="session_aborted",
            session_id=session.id,
            payload={
                "reason": "cost_limit_exceeded",
                "total_cost_usd": current,
                "limit_usd": limit,
            },
        ),
    )
    raise CostLimitExceeded(
        f"session cost ${current:.4f} exceeded limit ${limit:.2f}"
    )
