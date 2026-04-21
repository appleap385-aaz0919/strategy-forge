"""Team 1 — Requirements Intake agent."""
from __future__ import annotations

import json
import re
from typing import Any

from strategy_forge.agents.base import BaseAgent
from strategy_forge.llm.types import LLMResponse

# Match the first JSON object in the response (tolerant of pre/post text).
_JSON_OBJ_RE = re.compile(r"\{[\s\S]*\}")


class Team1IntakeAgent(BaseAgent):
    name = "Team1_Intake"

    def describe(self) -> str:
        return "요구사항 분석 — 아이디어 완전성 평가 및 추가 질문 생성."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        data = _extract_json(response.text)
        structured: dict[str, Any] = {
            "status": data.get("status", "need_more_info"),
            "attempt": int(data.get("attempt", 1)),
            "missing_items": data.get("missing_items", []) or [],
            "questions": data.get("questions", []) or [],
            "partial_spec": data.get("partial_spec") or {},
            "idea_spec": data.get("idea_spec"),
        }
        if structured["status"] not in ("complete", "need_more_info"):
            structured["status"] = "need_more_info"
        return structured, []


def _extract_json(text: str) -> dict[str, Any]:
    """Best-effort JSON extraction from an LLM response."""
    text = text.strip()
    # Strip ```json fences if present.
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    match = _JSON_OBJ_RE.search(text)
    if match:
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError:
            return {}
    return {}
