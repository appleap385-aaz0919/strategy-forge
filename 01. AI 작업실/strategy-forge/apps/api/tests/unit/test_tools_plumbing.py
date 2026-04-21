"""Real-mode readiness: verify prompt-frontmatter ``tools`` actually reach
the LLM backend. Mock mode ignores tools, so this is a bug class that only
shows up in api/bridge mode unless explicitly tested.
"""
from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from strategy_forge.agents.base import AgentInput
from strategy_forge.agents.team2_market import Team2MarketAgent
from strategy_forge.agents.team5_reporter import Team5ReporterAgent
from strategy_forge.llm.client import _translate_tools_for_anthropic
from strategy_forge.llm.tracker import CallUsage
from strategy_forge.llm.types import LLMResponse


# ---------------------------------------------------------------------------
# BaseAgent → LLMRequest.tools plumbing
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.unit
async def test_team2_agent_includes_web_search_in_request() -> None:
    """Team2_Market frontmatter declares ``tools: [web_search]`` — the
    agent MUST forward that to the LLM client."""
    captured: dict = {}

    async def _capture(request):  # type: ignore[no-untyped-def]
        captured["request"] = request
        return LLMResponse(
            text="",
            stop_reason="end_turn",
            usage=CallUsage.from_counts(
                model=request.model,
                input_tokens=0,
                output_tokens=0,
                duration_sec=0.0,
            ),
            raw={},
        )

    with patch("strategy_forge.agents.base.llm_invoke", side_effect=_capture):
        agent = Team2MarketAgent()
        await agent.run(AgentInput(user_message="market", locale="ko"))

    request = captured["request"]
    names = [t.get("name") for t in request.tools]
    assert "web_search" in names, (
        f"Team2_Market prompt frontmatter has web_search but it wasn't "
        f"forwarded. Got tools={request.tools}"
    )


@pytest.mark.asyncio
@pytest.mark.unit
async def test_team5_agent_has_no_tools() -> None:
    """Sanity: Team 5 frontmatter is ``tools: []`` — request.tools empty."""
    captured: dict = {}

    async def _capture(request):  # type: ignore[no-untyped-def]
        captured["request"] = request
        return LLMResponse(
            text="",
            stop_reason="end_turn",
            usage=CallUsage.from_counts(
                model=request.model,
                input_tokens=0,
                output_tokens=0,
                duration_sec=0.0,
            ),
            raw={},
        )

    with patch("strategy_forge.agents.base.llm_invoke", side_effect=_capture):
        agent = Team5ReporterAgent()
        await agent.run(AgentInput(user_message="report", locale="ko"))

    assert captured["request"].tools == []


# ---------------------------------------------------------------------------
# API backend: string → Anthropic tool dict translation
# ---------------------------------------------------------------------------


@pytest.mark.unit
def test_translate_web_search_to_anthropic_schema() -> None:
    out = _translate_tools_for_anthropic([{"name": "web_search"}])
    assert out == [{"type": "web_search_20250305", "name": "web_search"}]


@pytest.mark.unit
def test_translate_web_fetch_to_anthropic_schema() -> None:
    out = _translate_tools_for_anthropic([{"name": "web_fetch"}])
    assert out == [{"type": "web_fetch_20250305", "name": "web_fetch"}]


@pytest.mark.unit
def test_translate_unknown_tool_passes_through() -> None:
    """Unknown names are passed verbatim so callers can supply pre-formed
    tool dicts (e.g. custom MCP tools) directly."""
    custom = {"name": "custom_tool", "description": "..."}
    out = _translate_tools_for_anthropic([custom])
    assert out == [custom]


@pytest.mark.unit
def test_translate_empty_list_is_empty() -> None:
    assert _translate_tools_for_anthropic([]) == []
