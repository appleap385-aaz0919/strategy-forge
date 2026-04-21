"""Team 3 — Feasibility assessment agent."""
from __future__ import annotations

from typing import Any

from strategy_forge.agents.base import BaseAgent
from strategy_forge.agents.team2_market import _extract_structured
from strategy_forge.llm.types import LLMResponse


class Team3FeasibilityAgent(BaseAgent):
    name = "Team3_Feasibility"

    def describe(self) -> str:
        return "사업성 검토 — Unit Economics, 3시나리오 재무, 스코어카드, Go/Hold 권고."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        structured = _extract_structured(response.text or "")
        return structured, []
