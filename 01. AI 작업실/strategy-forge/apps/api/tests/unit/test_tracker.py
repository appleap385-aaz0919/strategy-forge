"""Unit tests for token/cost tracker."""
from __future__ import annotations

from strategy_forge.llm.tracker import CallUsage, calc_cost_usd


def test_opus_cost_calculation() -> None:
    # 1M input + 1M output at Opus pricing ($15 + $75)
    cost = calc_cost_usd("claude-opus-4-7", 1_000_000, 1_000_000)
    assert cost == 90.0


def test_haiku_cheaper_than_opus() -> None:
    haiku = calc_cost_usd("claude-haiku-4-5-20251001", 10_000, 10_000)
    opus = calc_cost_usd("claude-opus-4-7", 10_000, 10_000)
    assert haiku < opus


def test_unknown_model_falls_back_to_opus() -> None:
    cost_unknown = calc_cost_usd("claude-unknown-xyz", 1_000_000, 1_000_000)
    cost_opus = calc_cost_usd("claude-opus-4-7", 1_000_000, 1_000_000)
    assert cost_unknown == cost_opus


def test_call_usage_factory() -> None:
    usage = CallUsage.from_counts(
        model="claude-opus-4-7",
        input_tokens=1000,
        output_tokens=500,
        duration_sec=1.2345,
    )
    assert usage.duration_sec == 1.234  # rounded to 3 decimals
    assert usage.cost_usd > 0
