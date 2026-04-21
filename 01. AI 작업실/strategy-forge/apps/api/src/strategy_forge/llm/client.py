"""Anthropic client wrapper with retry + mock toggle.

Exports:
    ``invoke(request)`` — async function, returns ``LLMResponse``.

When ``settings.llm_mock`` is true or ``ANTHROPIC_API_KEY`` is missing, calls
are routed through :mod:`strategy_forge.llm.mock`.
"""
from __future__ import annotations

import time
from typing import Any

from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from strategy_forge.config import get_settings
from strategy_forge.llm.mock import mock_invoke
from strategy_forge.llm.tracker import CallUsage
from strategy_forge.llm.types import LLMRequest, LLMResponse
from strategy_forge.logging_setup import get_logger

logger = get_logger(__name__)


class LLMProviderError(RuntimeError):
    """Raised when the upstream LLM provider returns an unrecoverable error."""


def _resolve_backend() -> str:
    """Pick the LLM backend based on env. Precedence:

    1. ``LLM_BACKEND`` explicit value (``mock``/``api``/``bridge``) wins
    2. Legacy ``LLM_MOCK=true`` → mock
    3. No API key → mock (fail-safe)
    4. Else → api
    """
    settings = get_settings()
    if settings.llm_backend:
        return settings.llm_backend
    if settings.llm_mock:
        return "mock"
    if not settings.anthropic_api_key:
        return "mock"
    return "api"


def _should_use_mock() -> bool:
    """Back-compat alias — kept so unit tests that import this still pass."""
    return _resolve_backend() == "mock"


# Map prompt-frontmatter tool names (e.g., "web_search") to the structured
# tool definitions the Anthropic Messages API expects. Extend this table
# when a new built-in tool is needed.
_ANTHROPIC_TOOL_TRANSLATIONS: dict[str, dict[str, Any]] = {
    "web_search": {"type": "web_search_20250305", "name": "web_search"},
    "web_fetch": {"type": "web_fetch_20250305", "name": "web_fetch"},
}


def _translate_tools_for_anthropic(
    tools: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Convert the generic ``[{"name": "web_search"}, ...]`` list produced by
    BaseAgent into the typed dicts required by Anthropic's API.

    Unknown tool names are passed through verbatim — this allows callers to
    supply fully-formed tool dicts directly when needed.
    """
    out: list[dict[str, Any]] = []
    for t in tools:
        name = t.get("name")
        if isinstance(name, str) and name in _ANTHROPIC_TOOL_TRANSLATIONS:
            out.append(_ANTHROPIC_TOOL_TRANSLATIONS[name])
        else:
            out.append(t)
    return out


async def _real_invoke(request: LLMRequest) -> LLMResponse:
    # Import lazily so mock-only environments don't require the SDK at import time.
    try:
        from anthropic import AsyncAnthropic
    except ImportError as exc:  # pragma: no cover - defensive
        raise LLMProviderError("anthropic SDK is not installed") from exc

    settings = get_settings()
    client = AsyncAnthropic(api_key=settings.anthropic_api_key)

    messages = [{"role": m.role, "content": m.content} for m in request.messages]
    kwargs: dict[str, Any] = {
        "model": request.model,
        "max_tokens": request.max_tokens,
        "temperature": request.temperature,
        "messages": messages,
    }
    if request.system:
        kwargs["system"] = request.system
    if request.tools:
        kwargs["tools"] = _translate_tools_for_anthropic(request.tools)

    start = time.monotonic()
    response = await client.messages.create(**kwargs)
    elapsed = time.monotonic() - start

    # Extract text parts (ignore tool-use blocks for Phase 1 hello agent).
    parts: list[str] = []
    for block in response.content:
        block_type = getattr(block, "type", None)
        if block_type == "text":
            parts.append(getattr(block, "text", ""))
    text = "\n".join(p for p in parts if p)

    usage = CallUsage.from_counts(
        model=request.model,
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        duration_sec=elapsed,
    )
    return LLMResponse(
        text=text,
        stop_reason=response.stop_reason,
        usage=usage,
        raw=response.model_dump(mode="json") if hasattr(response, "model_dump") else {},
    )


async def invoke(request: LLMRequest) -> LLMResponse:
    """Invoke the configured LLM. Routes to mock / api / bridge backend."""
    backend = _resolve_backend()
    logger.info(
        "llm.invoke",
        mode=backend,
        model=request.model,
        agent=request.metadata.get("agent"),
    )

    if backend == "mock":
        return await mock_invoke(request)

    if backend == "bridge":
        # Lazy import so test environments without httpx loaded cleanly work.
        from strategy_forge.llm.bridge import bridge_invoke

        # No retry loop here — the bridge is local and failures (missing CLI,
        # OAuth expired) are typically user-actionable. Surface them fast.
        return await bridge_invoke(request)

    # backend == "api"
    async for attempt in AsyncRetrying(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=30),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    ):
        with attempt:
            return await _real_invoke(request)
    # Unreachable: AsyncRetrying always returns or raises.
    raise LLMProviderError("LLM invocation failed without exception")  # pragma: no cover
