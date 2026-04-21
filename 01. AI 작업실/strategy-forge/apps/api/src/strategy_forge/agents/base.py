"""BaseAgent abstract class and shared DTOs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from strategy_forge.agents.prompts_loader import PromptSpec, load_prompt
from strategy_forge.llm.client import invoke as llm_invoke
from strategy_forge.llm.tracker import CallUsage
from strategy_forge.llm.types import LLMMessage, LLMRequest, LLMResponse
from strategy_forge.logging_setup import get_logger

logger = get_logger(__name__)


class AgentInput(BaseModel):
    """Structured input for an agent call."""

    variables: dict[str, Any] = Field(default_factory=dict)
    user_message: str
    rework_feedback: dict[str, Any] | None = None
    locale: str = "ko"


class AgentOutput(BaseModel):
    """Structured output returned by every agent."""

    agent: str
    content: str
    structured: dict[str, Any] = Field(default_factory=dict)
    references: list[dict[str, Any]] = Field(default_factory=list)
    usage: CallUsage
    raw_response: dict[str, Any] = Field(default_factory=dict)

    model_config = {"arbitrary_types_allowed": True}


class BaseAgent(ABC):
    """Abstract base class for all agents.

    Subclasses must set :attr:`name` and typically override :meth:`parse`.
    The default :meth:`run` loads the prompt file, renders it, invokes the
    LLM, and returns an :class:`AgentOutput`.
    """

    name: str = "BaseAgent"

    def __init__(self, prompt_name: str | None = None, model_override: str | None = None) -> None:
        self.prompt: PromptSpec = load_prompt(prompt_name or self.name)
        self.model = model_override or self.prompt.model

    # ------------------------------------------------------------------
    # Template methods
    # ------------------------------------------------------------------
    def build_system_prompt(self, inp: AgentInput) -> str:
        vars_ = {
            **inp.variables,
            "language_instruction": self._language_instruction(inp.locale),
            "locale": inp.locale,
        }
        return self.prompt.render(vars_)

    def _language_instruction(self, locale: str) -> str:
        if locale == "en":
            return "Write all outputs in English."
        return "모든 출력은 한국어로 작성합니다."

    def build_messages(self, inp: AgentInput) -> list[LLMMessage]:
        msgs: list[LLMMessage] = [LLMMessage(role="user", content=inp.user_message)]
        if inp.rework_feedback:
            msgs.append(
                LLMMessage(
                    role="user",
                    content=f"[재작업 피드백]\n{inp.rework_feedback}",
                )
            )
        return msgs

    # ------------------------------------------------------------------
    # Parsing — subclasses override as needed.
    # ------------------------------------------------------------------
    def parse(self, response: LLMResponse) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        """Return ``(structured, references)``. Default: empty dicts."""
        return {}, []

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    async def run(self, inp: AgentInput) -> AgentOutput:
        system = self.build_system_prompt(inp)
        messages = self.build_messages(inp)
        # Map prompt-frontmatter tool names to provider-agnostic string list.
        # The LLM client translates them per-backend (api → Anthropic tool
        # dicts; bridge → Claude Code SDK options; mock → ignored).
        tools_hint: list[dict[str, Any]] = [
            {"name": t} for t in self.prompt.tools
        ]
        request = LLMRequest(
            model=self.model,
            system=system,
            messages=messages,
            max_tokens=self.prompt.max_tokens,
            tools=tools_hint,
            metadata={
                "agent": self.name,
                # ``scenario`` is a MOCK-ONLY hint for fixture selection.
                # Real (api/bridge) backends ignore it — the LLM decides
                # pass/fail from prompt content alone.
                "scenario": inp.variables.get("scenario", "default"),
            },
        )
        logger.info("agent.run.start", agent=self.name, model=self.model)
        response = await llm_invoke(request)
        structured, references = self.parse(response)
        output = AgentOutput(
            agent=self.name,
            content=response.text,
            structured=structured,
            references=references,
            usage=response.usage,
            raw_response=response.raw,
        )
        logger.info(
            "agent.run.end",
            agent=self.name,
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            cost_usd=response.usage.cost_usd,
            duration_sec=response.usage.duration_sec,
        )
        return output

    # ------------------------------------------------------------------
    # Convenience
    # ------------------------------------------------------------------
    @abstractmethod
    def describe(self) -> str:
        """One-line agent description (for UI/logs)."""
        raise NotImplementedError
