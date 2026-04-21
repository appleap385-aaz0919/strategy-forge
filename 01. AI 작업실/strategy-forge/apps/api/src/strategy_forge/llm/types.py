"""Shared LLM DTOs (provider-neutral)."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from strategy_forge.llm.tracker import CallUsage


class LLMMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class LLMRequest(BaseModel):
    model: str
    system: str | None = None
    messages: list[LLMMessage]
    max_tokens: int = 4096
    temperature: float = 1.0
    tools: list[dict[str, Any]] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class LLMResponse(BaseModel):
    text: str
    stop_reason: str | None = None
    usage: CallUsage
    raw: dict[str, Any] = Field(default_factory=dict)

    model_config = {"arbitrary_types_allowed": True}
