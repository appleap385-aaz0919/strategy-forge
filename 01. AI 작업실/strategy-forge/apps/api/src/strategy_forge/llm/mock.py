"""Mock LLM implementation.

When ``LLM_MOCK=true`` this module returns canned responses keyed by
``(agent_name, scenario)``.  Responses live under
``tests/fixtures/mock_responses/{agent}_{scenario}.json``; when a fixture is
missing the mock falls back to a generic echo response so the pipeline can
still run end-to-end during early development.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from strategy_forge.llm.tracker import CallUsage
from strategy_forge.llm.types import LLMRequest, LLMResponse

FIXTURE_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "mock_responses"


def _fixture_path(agent: str, scenario: str) -> Path:
    return FIXTURE_DIR / f"{agent}_{scenario}.json"


def load_fixture(agent: str, scenario: str = "default") -> dict[str, Any] | None:
    path = _fixture_path(agent, scenario)
    if not path.exists():
        return None
    with path.open(encoding="utf-8") as fh:
        return json.load(fh)


def _generic_echo(request: LLMRequest) -> str:
    """Fallback: echo the last user message so Phase 0/1 smoke tests still pass."""
    last = request.messages[-1].content if request.messages else ""
    return (
        "[MOCK ECHO]\n"
        f"system: {(request.system or '')[:80]}...\n"
        f"last_user: {last[:200]}"
    )


async def mock_invoke(request: LLMRequest) -> LLMResponse:
    start = time.monotonic()
    agent = str(request.metadata.get("agent", "generic"))
    scenario = str(request.metadata.get("scenario", "default"))

    fixture = load_fixture(agent, scenario)
    if fixture is not None:
        text = fixture.get("text") or json.dumps(fixture, ensure_ascii=False)
        input_tokens = int(fixture.get("input_tokens", 500))
        output_tokens = int(fixture.get("output_tokens", 500))
        raw = fixture
    else:
        text = _generic_echo(request)
        input_tokens = sum(len(m.content) for m in request.messages) // 4
        output_tokens = len(text) // 4
        raw = {"mock": True, "agent": agent, "scenario": scenario}

    usage = CallUsage.from_counts(
        model=request.model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        duration_sec=time.monotonic() - start,
    )
    return LLMResponse(text=text, stop_reason="end_turn", usage=usage, raw=raw)
