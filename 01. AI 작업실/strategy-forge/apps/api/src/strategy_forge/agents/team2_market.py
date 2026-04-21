"""Team 2 — Market analysis agent."""
from __future__ import annotations

import json
import re
from typing import Any

from strategy_forge.agents.base import BaseAgent
from strategy_forge.llm.types import LLMResponse

_JSON_FENCE_RE = re.compile(r"```json\s*(\{[\s\S]*?\})\s*```", re.MULTILINE)
_JSON_ANY_FENCE_RE = re.compile(r"```\s*(\{[\s\S]*?\})\s*```", re.MULTILINE)


class Team2MarketAgent(BaseAgent):
    name = "Team2_Market"

    def describe(self) -> str:
        return "시장성 분석 — TAM/SAM/SOM, 경쟁사, 트렌드, 포지셔닝 (출처 기반)."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        text = response.text or ""
        structured = _extract_structured(text)
        references = structured.get("references", []) if isinstance(structured, dict) else []
        if not isinstance(references, list):
            references = []
        return structured, references


def _extract_structured(text: str) -> dict[str, Any]:
    """Prefer a ```json fenced block; fall back to any fenced block or trailing JSON."""
    match = _JSON_FENCE_RE.search(text) or _JSON_ANY_FENCE_RE.search(text)
    candidate: str | None = match.group(1) if match else None

    if candidate:
        try:
            return json.loads(candidate)
        except json.JSONDecodeError:
            pass

    # Fallback: last {...} block in the text.
    last_open = text.rfind("{")
    last_close = text.rfind("}")
    if last_open != -1 and last_close > last_open:
        try:
            return json.loads(text[last_open : last_close + 1])
        except json.JSONDecodeError:
            return {}
    return {}
