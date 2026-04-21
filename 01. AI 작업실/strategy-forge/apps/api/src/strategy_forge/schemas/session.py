"""Pydantic DTOs for session endpoints."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class IdeaInput(BaseModel):
    one_liner: str | None = Field(default=None)
    problem: str | None = None
    solution: str | None = None
    target: str | None = None
    competition: str | None = None
    revenue_model: str | None = None
    capability: str | None = None
    stage: str | None = None
    goals: str | None = None
    constraints: str | None = None
    free_form: str | None = None


class SessionCreateRequest(BaseModel):
    locale: Literal["ko", "en"] = "ko"


class SessionCreateResponse(BaseModel):
    session_id: str
    anon_user_id: str
    locale: str
    state: str


class IdeaSubmitRequest(BaseModel):
    idea: IdeaInput


class AnswerSubmitRequest(BaseModel):
    answers: dict[str, str]


class Team1Status(BaseModel):
    status: Literal["complete", "need_more_info"]
    attempt: int
    questions: list[str] = Field(default_factory=list)
    missing_items: list[str] = Field(default_factory=list)
    idea_spec: dict[str, Any] | None = None
    partial_spec: dict[str, Any] | None = None


class AgentOutputSummary(BaseModel):
    id: str
    agent_name: str
    attempt: int
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    duration_sec: float
    created_at: datetime


class AgentOutputDetail(AgentOutputSummary):
    content_md: str | None = None
    structured: dict[str, Any] = Field(default_factory=dict)
    references: list[dict[str, Any]] = Field(default_factory=list)


class ValidationSummary(BaseModel):
    id: str
    target_agent: str
    target_attempt: int
    validator_name: str
    total_score: int
    passed: bool
    section_scores: dict[str, Any] = Field(default_factory=dict)
    critical_issues: list[dict[str, Any]] = Field(default_factory=list)
    minor_issues: list[dict[str, Any]] = Field(default_factory=list)
    must_fix_top3: list[str] = Field(default_factory=list)
    rework_guide: str | None = None
    created_at: datetime


class DebateRoundSummary(BaseModel):
    id: str
    debate_attempt: int
    round_num: int
    team_scores: dict[str, int] = Field(default_factory=dict)
    strategies: dict[str, Any] = Field(default_factory=dict)
    log_md: str | None = None
    created_at: datetime


class AgentCostBreakdown(BaseModel):
    agent_name: str
    calls: int
    input_tokens: int
    output_tokens: int
    cost_usd: float


class CostSummary(BaseModel):
    total_cost_usd: float
    limit_usd: float
    usage_pct: float
    total_input_tokens: int
    total_output_tokens: int
    by_agent: list[AgentCostBreakdown] = Field(default_factory=list)


class SessionDetailResponse(BaseModel):
    id: str
    anon_user_id: str
    locale: str
    state: str
    created_at: datetime
    updated_at: datetime
    total_input_tokens: int
    total_output_tokens: int
    total_cost_usd: float
    team1: Team1Status | None = None
    outputs: list[AgentOutputSummary] = Field(default_factory=list)
    validations: list[ValidationSummary] = Field(default_factory=list)
    debate_rounds: list[DebateRoundSummary] = Field(default_factory=list)
