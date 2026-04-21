"""Team 4 strategy debate engine.

Runs up to 5 rounds of 3-team strategy generation + Team 4-4 scoring.
Terminates early if any team reaches ``debate_early_exit_score`` (default 90).
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.agents.base import AgentInput
from strategy_forge.agents.team4_strategists import (
    Team4DisruptiveAgent,
    Team4OrthodoxAgent,
    Team4PlatformAgent,
    Team4ScorerAgent,
)
from strategy_forge.config import get_settings
from strategy_forge.events.bus import persist_and_publish
from strategy_forge.events.types import Event
from strategy_forge.logging_setup import get_logger
from strategy_forge.models.session import (
    AgentOutput as AgentOutputModel,
)
from strategy_forge.models.session import (
    DebateRound,
    Session,
)

logger = get_logger(__name__)

ROUND_LABELS: dict[int, str] = {
    1: "발표 (Opening)",
    2: "상호 비평 (Cross-Examination)",
    3: "방어 & 반론 (Defense)",
    4: "벤치마킹 (Cross-pollination)",
    5: "재평가 (Final Re-evaluation)",
}

STRATEGY_AGENTS = {
    "Team4_1_Orthodox": Team4OrthodoxAgent,
    "Team4_2_Disruptive": Team4DisruptiveAgent,
    "Team4_3_Platform": Team4PlatformAgent,
}


class DebateScoringError(RuntimeError):
    """Raised when a debate finishes without usable team scores.

    The caller (typically ``run_team4_pipeline``) is expected to catch this
    and transition the session to ``ABORTED`` with a ``session_aborted``
    event so SSE clients escape their intermediate state.
    """


@dataclass
class DebateResult:
    winner_agent: str
    winner_output_id: str
    winner_score: int
    rounds_run: int
    final_scores: dict[str, int]
    all_round_scores: list[dict[str, int]]


async def _save_agent_output(
    db: AsyncSession,
    session: Session,
    agent_name: str,
    model: str,
    attempt: int,
    out,  # AgentOutput DTO
) -> str:
    row = AgentOutputModel(
        session_id=session.id,
        agent_name=agent_name,
        attempt=attempt,
        model=model,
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


def _build_strategy_message(
    *,
    round_num: int,
    idea_spec: dict[str, Any],
    market_structured: dict[str, Any],
    feasibility_structured: dict[str, Any],
    prior_rounds: list[dict[str, Any]],
) -> str:
    parts = [
        f"[현재 라운드] {round_num} / 5 — {ROUND_LABELS.get(round_num, '')}",
        "\n[아이디어 명세]",
        json.dumps(idea_spec, ensure_ascii=False, indent=2),
        "\n[Team 2 시장 분석 요약]",
        json.dumps(market_structured, ensure_ascii=False, indent=2),
        "\n[Team 3 사업성 권고]",
        json.dumps(feasibility_structured, ensure_ascii=False, indent=2),
    ]
    if prior_rounds and round_num >= 2:
        parts.append("\n[이전 라운드 요약 — 타 팀 전략 참고용]")
        for r in prior_rounds[-2:]:  # last 2 rounds only
            parts.append(
                f"Round {r['round_num']}: scores={r['team_scores']}, "
                f"notes={r.get('round_notes', '')[:200]}"
            )
    parts.append(
        "\n본인 철학을 유지하며 이 라운드에 맞는 전략을 작성하세요."
        " Markdown 본문 + 마지막 JSON 코드펜스 형식."
    )
    return "\n".join(parts)


def _build_scorer_message(
    *,
    round_num: int,
    team_outputs: dict[str, Any],
) -> str:
    parts = [
        f"[라운드] {round_num} / 5",
        "\n세 팀의 전략을 동시에 평가하고, 100점 만점 점수와 한 줄 평을 JSON으로 반환합니다.",
    ]
    for team, out in team_outputs.items():
        parts.append(f"\n--- {team} 전략 ---")
        parts.append((out.content or "")[:2000])
    return "\n".join(parts)


async def run_debate(
    db: AsyncSession,
    session: Session,
    *,
    debate_attempt: int,
    idea_spec: dict[str, Any],
    market_structured: dict[str, Any],
    feasibility_structured: dict[str, Any],
    max_rounds: int | None = None,
    early_exit_score: int | None = None,
) -> DebateResult:
    settings = get_settings()
    max_rounds = max_rounds or settings.max_debate_rounds
    early_exit_score = early_exit_score or settings.debate_early_exit_score

    all_round_scores: list[dict[str, int]] = []
    prior_rounds: list[dict[str, Any]] = []
    final_scores: dict[str, int] = {}
    rounds_run = 0
    winner_output_ids: dict[str, str] = {}  # agent_name → latest output id

    scorer = Team4ScorerAgent()

    for round_num in range(1, max_rounds + 1):
        rounds_run = round_num

        await persist_and_publish(
            db,
            event=Event(
                type="agent_started",
                session_id=session.id,
                payload={
                    "agent": "Team4_Debate",
                    "attempt": debate_attempt,
                    "round_num": round_num,
                    "round_label": ROUND_LABELS.get(round_num, ""),
                },
            ),
        )

        # 1. Run each strategy team for this round.
        team_outputs: dict[str, Any] = {}
        strategies_for_db: dict[str, Any] = {}

        for team_name, agent_cls in STRATEGY_AGENTS.items():
            agent = agent_cls()
            message = _build_strategy_message(
                round_num=round_num,
                idea_spec=idea_spec,
                market_structured=market_structured,
                feasibility_structured=feasibility_structured,
                prior_rounds=prior_rounds,
            )
            output = await agent.run(
                AgentInput(
                    user_message=message,
                    locale=session.locale,
                    variables={
                        "round_num": str(round_num),
                        "idea_one_liner": idea_spec.get("one_liner", ""),
                        "market_summary": json.dumps(
                            market_structured.get("attractiveness_score", {}),
                            ensure_ascii=False,
                        ),
                        "feasibility_recommendation": str(
                            feasibility_structured.get("recommendation", "")
                        ),
                        "scenario": "default",
                    },
                )
            )
            output_id = await _save_agent_output(
                db, session, team_name, agent.model, round_num, output
            )
            winner_output_ids[team_name] = output_id
            team_outputs[team_name] = output
            # Fallback chain: ``one_page_summary`` field → first 1500 chars of
            # raw markdown → empty. Ensures the UI always has *something* to
            # render even when the LLM omits the structured summary field
            # (which happens in Bridge mode under prompt-adherence variance).
            summary = output.structured.get("one_page_summary", "") or (
                (output.content or "")[:1500]
            )
            strategies_for_db[team_name] = {
                "output_id": output_id,
                "structured": output.structured,
                "summary": summary,
                # Raw content excerpt — UI uses this if summary still empty.
                "content_excerpt": (output.content or "")[:2000],
            }

        # 2. Team 4-4 scores all three.
        scorer_output = await scorer.run(
            AgentInput(
                user_message=_build_scorer_message(
                    round_num=round_num, team_outputs=team_outputs
                ),
                locale=session.locale,
                variables={"scenario": f"round{round_num}", "round_num": str(round_num)},
            )
        )
        await _save_agent_output(
            db, session, scorer.name, scorer.model, round_num, scorer_output
        )

        scores_raw = scorer_output.structured.get("team_scores", {}) or {}
        round_scores: dict[str, int] = {}
        for team, raw in scores_raw.items():
            try:
                round_scores[team] = int(raw)
            except (TypeError, ValueError):
                logger.warning(
                    "debate.score_cast_failed",
                    session_id=session.id,
                    round_num=round_num,
                    team=team,
                    raw=str(raw),
                )
        final_scores = round_scores
        all_round_scores.append(round_scores)

        # 3. Persist DebateRound.
        db.add(
            DebateRound(
                session_id=session.id,
                debate_attempt=debate_attempt,
                round_num=round_num,
                team_scores=round_scores,
                strategies=strategies_for_db,
                critiques={},
                log_md=scorer_output.structured.get("round_notes", ""),
            )
        )

        await persist_and_publish(
            db,
            event=Event(
                type="agent_completed",
                session_id=session.id,
                payload={
                    "agent": "Team4_Debate",
                    "attempt": debate_attempt,
                    "round_num": round_num,
                    "round_label": ROUND_LABELS.get(round_num, ""),
                    "team_scores": round_scores,
                    "round_notes": scorer_output.structured.get("round_notes", ""),
                },
            ),
        )

        # 4. Early exit check.
        if round_scores:
            max_team = max(round_scores, key=round_scores.get)
            if round_scores[max_team] >= early_exit_score:
                logger.info(
                    "debate.early_exit",
                    session_id=session.id,
                    round_num=round_num,
                    winner=max_team,
                    score=round_scores[max_team],
                )
                break

        prior_rounds.append(
            {
                "round_num": round_num,
                "team_scores": round_scores,
                "round_notes": scorer_output.structured.get("round_notes", ""),
            }
        )

    # Pick winner — highest final score. If scoring produced nothing at all
    # (e.g., missing fixture, LLM returned malformed JSON), raise a typed
    # error so the caller can abort the session cleanly instead of letting
    # `max()` crash on an empty sequence.
    if not final_scores:
        raise DebateScoringError(
            f"No valid team scores after {rounds_run} round(s)"
        )

    winner_agent = max(final_scores, key=final_scores.get)
    winner_score = final_scores[winner_agent]
    winner_output_id = winner_output_ids.get(winner_agent)
    if winner_output_id is None:
        raise DebateScoringError(
            f"Winner {winner_agent} has no saved strategy output"
        )

    return DebateResult(
        winner_agent=winner_agent,
        winner_output_id=winner_output_id,
        winner_score=winner_score,
        rounds_run=rounds_run,
        final_scores=final_scores,
        all_round_scores=all_round_scores,
    )
