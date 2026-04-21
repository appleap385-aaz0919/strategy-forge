"""Team 4-1 / 4-2 / 4-3 strategy agents + Team 4-4 scoring agents."""
from __future__ import annotations

from typing import Any

from strategy_forge.agents.base import BaseAgent
from strategy_forge.agents.team1_intake import _extract_json
from strategy_forge.agents.team2_market import _extract_structured
from strategy_forge.config import get_settings
from strategy_forge.llm.types import LLMResponse


class Team4OrthodoxAgent(BaseAgent):
    name = "Team4_1_Orthodox"

    def describe(self) -> str:
        return "정공법 전략가 — 본질 가치, 정면 경쟁, 시장 지배력."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        structured = _extract_structured(response.text or "")
        return structured, []


class Team4DisruptiveAgent(BaseAgent):
    name = "Team4_2_Disruptive"

    def describe(self) -> str:
        return "파괴적 혁신 전략가 — ERRC, Value Innovation, Low-end/New-market."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        structured = _extract_structured(response.text or "")
        return structured, []


class Team4PlatformAgent(BaseAgent):
    name = "Team4_3_Platform"

    def describe(self) -> str:
        return "플랫폼·생태계 전략가 — MSP, 네트워크 효과, 정책·표준."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        structured = _extract_structured(response.text or "")
        return structured, []


class Team4ScorerAgent(BaseAgent):
    """Per-round scorer — evaluates all three strategies simultaneously."""

    name = "Team4_4_Scorer"

    def describe(self) -> str:
        return "라운드 스코어러 — 3팀 전략 동시 평가."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        data = _extract_json(response.text)
        structured = {
            "round_num": int(data.get("round_num", 0)),
            "team_scores": data.get("team_scores", {}) or {},
            "team_summaries": data.get("team_summaries", {}) or {},
            "round_notes": data.get("round_notes", "") or "",
            "early_exit_recommendation": bool(data.get("early_exit_recommendation", False)),
        }
        return structured, []


class Team4FinalValidatorAgent(BaseAgent):
    name = "Team4_4_FinalValidator"

    def describe(self) -> str:
        return "전략 최종 검증 — 채택 전략 Pass/Reject 판정."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        data = _extract_json(response.text)
        threshold = get_settings().validation_threshold
        total = int(data.get("total_score", 0))
        # Python enforces the configured threshold (see team2_2_validator.py).
        passed = total >= threshold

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
