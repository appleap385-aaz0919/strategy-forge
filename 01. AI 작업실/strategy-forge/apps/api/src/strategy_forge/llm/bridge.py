"""Claude Code OAuth bridge client.

Routes LLM calls to a local Node.js service (``apps/claude-bridge``) that
uses the Claude Agent SDK with OAuth authentication. Lets the Python
backend call Claude without an ``ANTHROPIC_API_KEY`` — useful for demos
powered by a Claude Code subscription.

Activation: set ``LLM_BACKEND=bridge`` in ``.env`` and make sure the bridge
service is running (``pnpm --filter @strategy-forge/claude-bridge dev``).
"""
from __future__ import annotations

import time
from typing import Any

import httpx

from strategy_forge.config import get_settings
from strategy_forge.llm.tracker import CallUsage
from strategy_forge.llm.types import LLMRequest, LLMResponse
from strategy_forge.logging_setup import get_logger

logger = get_logger(__name__)


class BridgeUnavailable(RuntimeError):
    """Raised when the Node.js bridge is unreachable or returns an error."""


async def bridge_invoke(request: LLMRequest) -> LLMResponse:
    settings = get_settings()
    base = settings.claude_bridge_url.rstrip("/")
    url = f"{base}/invoke"

    payload: dict[str, Any] = {
        "system": request.system,
        "messages": [{"role": m.role, "content": m.content} for m in request.messages],
        "model": request.model,
        "max_tokens": request.max_tokens,
        # Tool names are forwarded as hints; the bridge maps the ones the
        # Claude Agent SDK supports (file/grep/etc). Anthropic's server-side
        # ``web_search`` tool is NOT available via the SDK's OAuth path, so
        # Team 2 in bridge mode effectively runs without live web search.
        "tools": [t["name"] for t in request.tools if t.get("name")],
        "metadata": request.metadata,
    }

    start = time.monotonic()
    try:
        async with httpx.AsyncClient(timeout=600.0) as client:
            resp = await client.post(url, json=payload)
    except httpx.RequestError as exc:
        raise BridgeUnavailable(
            f"claude-bridge unreachable at {base}. "
            "Start it with `scripts/dev-bridge.bat` or "
            "`pnpm --filter @strategy-forge/claude-bridge dev`. "
            f"Original error: {exc}"
        ) from exc

    if resp.status_code >= 400:
        raise BridgeUnavailable(
            f"claude-bridge returned {resp.status_code}: {resp.text[:300]}"
        )

    data = resp.json()
    elapsed = time.monotonic() - start

    text = str(data.get("text", ""))
    input_tokens = int(data.get("input_tokens", 0))
    output_tokens = int(data.get("output_tokens", 0))
    cost_usd_bridge = float(data.get("cost_usd", 0.0))

    # Use the authoritative cost reported by the SDK; token counts are
    # estimated on the bridge side (SDK does not expose them directly).
    usage = CallUsage(
        model=str(data.get("model", request.model)),
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_usd=round(cost_usd_bridge, 6),
        duration_sec=round(elapsed, 3),
    )

    logger.info(
        "llm.bridge.invoked",
        agent=request.metadata.get("agent"),
        cost_usd=cost_usd_bridge,
        elapsed_sec=round(elapsed, 3),
    )

    return LLMResponse(
        text=text,
        stop_reason=str(data.get("stop_reason", "end_turn")),
        usage=usage,
        raw={
            "bridge": True,
            "session_id": data.get("session_id", ""),
            "model": data.get("model", ""),
        },
    )
