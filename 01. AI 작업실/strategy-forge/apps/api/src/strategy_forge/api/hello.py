"""Phase 1 smoke-test route: POST /hello"""
from __future__ import annotations

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from strategy_forge.agents.base import AgentInput
from strategy_forge.agents.hello import HelloAgent

router = APIRouter(prefix="/hello", tags=["hello"])


class HelloRequest(BaseModel):
    message: str = Field(default="안녕")
    locale: Literal["ko", "en"] = "ko"


class HelloResponse(BaseModel):
    agent: str
    content: str
    model: str
    cost_usd: float
    input_tokens: int
    output_tokens: int
    duration_sec: float


@router.post("", response_model=HelloResponse)
async def hello(req: HelloRequest) -> HelloResponse:
    agent = HelloAgent()
    result = await agent.run(
        AgentInput(user_message=req.message, locale=req.locale)
    )
    return HelloResponse(
        agent=result.agent,
        content=result.content,
        model=agent.model,
        cost_usd=result.usage.cost_usd,
        input_tokens=result.usage.input_tokens,
        output_tokens=result.usage.output_tokens,
        duration_sec=result.usage.duration_sec,
    )
