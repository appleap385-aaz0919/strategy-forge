"""Team 5 — Final report writer.

Integrates Team 1~4 outputs into a single Markdown business execution report.
No validator stage — Team 5 output is the terminal pipeline product.
"""
from __future__ import annotations

from typing import Any

from strategy_forge.agents.base import BaseAgent
from strategy_forge.llm.types import LLMResponse


class Team5ReporterAgent(BaseAgent):
    name = "Team5_Reporter"

    def describe(self) -> str:
        return "최종 보고서 작성 — Part 0~9 통합 Markdown."

    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        # Team 5 output is plain Markdown; structured data is just a lightweight
        # summary that references the full Markdown content.
        text = response.text or ""
        structured = {
            "markdown_length": len(text),
            "has_exec_summary": "Executive Summary" in text or "Part 0" in text,
            "part_count": text.count("## Part "),
        }
        return structured, []
