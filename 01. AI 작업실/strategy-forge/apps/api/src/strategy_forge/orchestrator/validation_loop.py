"""Generic producer-validator loop used by Team 2 / 3 / 4 pipelines.

Responsibilities:
* Run the producer agent (re-sending rework feedback on retries).
* Persist the ``AgentOutput`` row.
* Run the validator agent and persist a ``Validation`` row.
* Publish ``agent_started`` / ``agent_completed`` / ``validation_result`` /
  ``rework_required`` events.
* Transition the session state at each step.
* Stop after ``max_attempts`` rejections and return a structured result.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.agents.base import AgentInput, BaseAgent, AgentOutput as AgentDTO
from strategy_forge.config import get_settings
from strategy_forge.events.bus import persist_and_publish
from strategy_forge.events.types import Event
from strategy_forge.logging_setup import get_logger
from strategy_forge.models.session import AgentOutput, Session, Validation
from strategy_forge.orchestrator.cost_guard import ensure_within_budget
from strategy_forge.state import SessionState

logger = get_logger(__name__)


@dataclass
class ValidationLoopResult:
    accepted: bool
    attempts: int
    best_output_id: str | None
    best_score: int
    last_validation: dict[str, Any]


async def _save_output(db: AsyncSession, session: Session, agent: BaseAgent, attempt: int, out: AgentDTO) -> str:
    row = AgentOutput(
        session_id=session.id,
        agent_name=agent.name,
        attempt=attempt,
        model=agent.model,
        content_md=out.content,
        structured=out.structured,
        references=out.references,
        input_tokens=out.usage.input_tokens,
        output_tokens=out.usage.output_tokens,
        cost_usd=float(out.usage.cost_usd),
        duration_sec=float(out.usage.duration_sec),
        raw_response=out.raw_response,
    )
    db.add(row)
    session.total_input_tokens += out.usage.input_tokens
    session.total_output_tokens += out.usage.output_tokens
    session.total_cost_usd = float(session.total_cost_usd) + float(out.usage.cost_usd)
    await db.flush()
    return row.id


async def _save_validation(
    db: AsyncSession,
    session: Session,
    target_agent: str,
    target_attempt: int,
    validator: BaseAgent,
    data: dict[str, Any],
) -> None:
    db.add(
        Validation(
            session_id=session.id,
            target_agent=target_agent,
            target_attempt=target_attempt,
            validator_name=validator.name,
            total_score=int(data.get("total_score", 0)),
            passed=bool(data.get("passed", False)),
            section_scores=data.get("section_scores") or {},
            critical_issues=data.get("critical_issues") or [],
            minor_issues=data.get("minor_issues") or [],
            must_fix_top3=data.get("must_fix_top3") or [],
            rework_guide=data.get("rework_guide") or None,
        )
    )


def _mock_scenario(agent_name: str, attempt: int, validator: bool) -> str:
    """Return the mock-fixture scenario hint for (agent, attempt).

    **MOCK-ONLY**. This value is attached to ``LLMRequest.metadata`` and is
    only consumed by :func:`strategy_forge.llm.mock.mock_invoke` to pick a
    fixture. Real backends (``api`` / ``bridge``) ignore it — the LLM's
    actual response drives the pass/reject decision via the validator's
    JSON output.

    Default pattern: first attempt rejects, second passes, so pipeline
    tests exercise the rework loop without needing a real LLM.
    """
    _ = (agent_name, validator)  # retained for future scenario routing
    return "reject" if attempt == 1 else "pass"


async def run_with_validation(
    db: AsyncSession,
    session: Session,
    *,
    producer: BaseAgent,
    validator: BaseAgent,
    build_producer_message: callable,  # type: ignore[type-arg]
    states_producer: tuple[SessionState, SessionState, SessionState],
    # (during_producer, during_validation, during_rework)
    success_state: SessionState,
    max_attempts: int | None = None,
    scenario_override_producer: str | None = None,
    scenario_override_validator: str | None = None,
) -> ValidationLoopResult:
    """Run producer → validator up to ``max_attempts`` times.

    ``build_producer_message(attempt, rework_feedback)`` must return the
    user-facing prompt for the producer on each attempt.
    """
    settings = get_settings()
    max_attempts = max_attempts or settings.max_rework_attempts

    best_score = -1
    best_output_id: str | None = None
    last_validation_data: dict[str, Any] = {}
    rework_feedback: dict[str, Any] | None = None

    producing_state, validating_state, rework_state = states_producer

    from strategy_forge.orchestrator.runner import transition  # avoid cycle at import

    for attempt in range(1, max_attempts + 1):
        # -- 0. Budget guard (before each attempt so a runaway retry loop
        #    can't drain budget unchecked). Raises CostLimitExceeded if over.
        await ensure_within_budget(db, session)

        # -- 1. Producer --
        await transition(db, session, producing_state)
        await persist_and_publish(
            db,
            event=Event(
                type="agent_started",
                session_id=session.id,
                payload={"agent": producer.name, "attempt": attempt},
            ),
        )
        prod_scenario = scenario_override_producer or _mock_scenario(producer.name, attempt, False)
        prod_input = AgentInput(
            user_message=build_producer_message(attempt, rework_feedback),
            locale=session.locale,
            rework_feedback=rework_feedback,
            variables={"scenario": prod_scenario},
        )
        prod_out = await producer.run(prod_input)
        output_id = await _save_output(db, session, producer, attempt, prod_out)
        await persist_and_publish(
            db,
            event=Event(
                type="agent_completed",
                session_id=session.id,
                payload={
                    "agent": producer.name,
                    "attempt": attempt,
                    "output_id": output_id,
                    "input_tokens": prod_out.usage.input_tokens,
                    "output_tokens": prod_out.usage.output_tokens,
                    "cost_usd": prod_out.usage.cost_usd,
                },
            ),
        )

        # -- 2. Validator --
        await transition(db, session, validating_state)
        await persist_and_publish(
            db,
            event=Event(
                type="agent_started",
                session_id=session.id,
                payload={"agent": validator.name, "attempt": attempt},
            ),
        )
        val_scenario = scenario_override_validator or _mock_scenario(validator.name, attempt, True)
        val_out = await validator.run(
            AgentInput(
                user_message=(
                    f"[검증 대상 — {producer.name} attempt={attempt}]\n"
                    f"{prod_out.content}"
                ),
                locale=session.locale,
                variables={"scenario": val_scenario},
            )
        )
        val_output_id = await _save_output(db, session, validator, attempt, val_out)
        validation_data = val_out.structured
        # Emit agent_completed so the UI's RunningIndicator can close the
        # matching agent_started and not think the validator is stuck
        # forever. validation_result is a richer domain event that follows.
        await persist_and_publish(
            db,
            event=Event(
                type="agent_completed",
                session_id=session.id,
                payload={
                    "agent": validator.name,
                    "attempt": attempt,
                    "output_id": val_output_id,
                    "cost_usd": val_out.usage.cost_usd,
                },
            ),
        )
        await _save_validation(
            db, session, producer.name, attempt, validator, validation_data
        )
        # Explicit flush: ensures the Validation row is durable before any
        # downstream event references it. Do not rely on autoflush —
        # crashes between _save_validation and persist_and_publish would
        # otherwise drop audit trail while cost counters are updated.
        await db.flush()
        await persist_and_publish(
            db,
            event=Event(
                type="validation_result",
                session_id=session.id,
                payload={
                    "target_agent": producer.name,
                    "attempt": attempt,
                    "total_score": int(validation_data.get("total_score", 0)),
                    "passed": bool(validation_data.get("passed", False)),
                    "must_fix_top3": validation_data.get("must_fix_top3", []),
                },
            ),
        )
        last_validation_data = validation_data
        score = int(validation_data.get("total_score", 0))
        if score > best_score:
            best_score = score
            best_output_id = output_id

        if bool(validation_data.get("passed", False)):
            await transition(db, session, success_state)
            return ValidationLoopResult(
                accepted=True,
                attempts=attempt,
                best_output_id=best_output_id,
                best_score=best_score,
                last_validation=validation_data,
            )

        # -- 3. Reject: rework if we have attempts left --
        if attempt < max_attempts:
            await transition(db, session, rework_state)
            await persist_and_publish(
                db,
                event=Event(
                    type="rework_required",
                    session_id=session.id,
                    payload={
                        "target_agent": producer.name,
                        "attempt": attempt,
                        "must_fix_top3": validation_data.get("must_fix_top3", []),
                        "rework_guide": validation_data.get("rework_guide") or "",
                    },
                ),
            )
            rework_feedback = {
                "must_fix_top3": validation_data.get("must_fix_top3", []),
                "critical_issues": validation_data.get("critical_issues", []),
                "rework_guide": validation_data.get("rework_guide") or "",
            }
            # producer scenario for next attempt defaults to "pass" after reject
            continue

    # Exhausted attempts.
    return ValidationLoopResult(
        accepted=False,
        attempts=max_attempts,
        best_output_id=best_output_id,
        best_score=best_score,
        last_validation=last_validation_data,
    )
