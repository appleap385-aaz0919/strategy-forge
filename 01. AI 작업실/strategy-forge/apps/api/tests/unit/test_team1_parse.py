"""Unit tests for Team 1 JSON extraction."""
from __future__ import annotations

from strategy_forge.agents.team1_intake import _extract_json


def test_extract_plain_json() -> None:
    out = _extract_json('{"status": "complete", "attempt": 1}')
    assert out["status"] == "complete"


def test_extract_json_in_code_fence() -> None:
    text = '```json\n{"status": "need_more_info", "questions": ["Q1"]}\n```'
    out = _extract_json(text)
    assert out["status"] == "need_more_info"
    assert out["questions"] == ["Q1"]


def test_extract_json_with_surrounding_text() -> None:
    text = "사전 설명...\n{\"status\": \"complete\"}\n이후 설명..."
    out = _extract_json(text)
    assert out["status"] == "complete"


def test_extract_json_failure_returns_empty() -> None:
    out = _extract_json("순수 텍스트, JSON 없음")
    assert out == {}
