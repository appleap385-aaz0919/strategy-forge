"""Token and cost tracking for LLM calls.

Pricing table is kept here explicitly so it is easy to audit and update.
All prices are USD per 1M tokens.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModelPricing:
    """Per-million-token pricing in USD."""

    input_per_mtok: float
    output_per_mtok: float


# NOTE: keep values conservative and update when Anthropic publishes new rates.
PRICING: dict[str, ModelPricing] = {
    # Opus 4.x tier
    "claude-opus-4-7": ModelPricing(input_per_mtok=15.0, output_per_mtok=75.0),
    "claude-opus-4-5": ModelPricing(input_per_mtok=15.0, output_per_mtok=75.0),
    # Sonnet 4.x tier
    "claude-sonnet-4-6": ModelPricing(input_per_mtok=3.0, output_per_mtok=15.0),
    # Haiku 4.x tier
    "claude-haiku-4-5-20251001": ModelPricing(input_per_mtok=1.0, output_per_mtok=5.0),
}

# Fallback when a model isn't listed — use Opus pricing to avoid under-estimation.
FALLBACK_PRICING = PRICING["claude-opus-4-7"]


def calc_cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    pricing = PRICING.get(model, FALLBACK_PRICING)
    cost = (input_tokens / 1_000_000) * pricing.input_per_mtok + (
        output_tokens / 1_000_000
    ) * pricing.output_per_mtok
    return round(cost, 6)


@dataclass
class CallUsage:
    """Usage record produced by each LLM invocation."""

    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    duration_sec: float

    @classmethod
    def from_counts(
        cls,
        model: str,
        input_tokens: int,
        output_tokens: int,
        duration_sec: float,
    ) -> "CallUsage":
        return cls(
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=calc_cost_usd(model, input_tokens, output_tokens),
            duration_sec=round(duration_sec, 3),
        )
