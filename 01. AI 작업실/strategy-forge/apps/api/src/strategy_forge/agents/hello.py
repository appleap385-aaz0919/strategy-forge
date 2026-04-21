"""Hello agent — Phase 1 smoke test agent.

Purpose: prove end-to-end plumbing (prompt loader → LLM client → BaseAgent
→ API route) works without any business logic. Not part of the production
pipeline.
"""
from __future__ import annotations

from strategy_forge.agents.base import BaseAgent


class HelloAgent(BaseAgent):
    name = "Hello"

    def describe(self) -> str:
        return "Phase 1 smoke-test agent (not used in production pipeline)."
