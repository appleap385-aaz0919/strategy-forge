"""Team 2-2 — Market analysis validator."""
from __future__ import annotations

from typing import Any

from strategy_forge.agents.base import BaseAgent
from strategy_forge.agents.team1_intake import _extract_json
from strategy_forge.config import get_settings
from strategy_forge.llm.types import LLMResponse
from strategy_forge.logging_setup import get_logger

logger = get_logger(__name__)


class Team2ValidatorAgent(BaseAgent):
    name = "Team2_2_Validator"

    def describe(self) -> str:
        return "시장성 분석 독립 검증 — 5영역 100점 스코어링."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        data = _extract_json(response.text)
        threshold = get_settings().validation_threshold

        total = int(data.get("total_score", 0))
        # Python enforces the configured threshold so a deployment can tune
        # it without editing prompt wording. The LLM's ``passed`` field is
        # informational only.
        passed = total >= threshold
        logger.info(
            "team2_validator.decision",
            total_score=total,
            threshold=threshold,
            passed=passed,
            llm_passed=data.get("passed"),
        )

        structured = {
            "total_score": total,
            "passed": passed,
            "section_scores": data.get("section_scores", {}) or {},
            "critical_issues": data.get("critical_issues", []) or [],
            "minor_issues": data.get("minor_issues", []) or [],
            "must_fix_top3": data.get("must_fix_top3", []) or [],
            "rework_guide": data.get("rework_guide") or "",
        }
        return structured, []
