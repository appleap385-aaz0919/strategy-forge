"""Prompt file loader with YAML frontmatter + placeholder substitution.

Prompt files live in ``apps/api/prompts/`` and are versioned in git.
Format::

    ---
    name: Team1_Intake
    model: claude-opus-4-7
    max_tokens: 8000
    tools: []
    version: 1.0
    ---
    # System prompt body (Markdown, with {{placeholder}} tokens)

Placeholders are substituted with the ``variables`` mapping at render time.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

PROMPTS_DIR = Path(__file__).resolve().parents[3] / "prompts"

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)
_PLACEHOLDER_RE = re.compile(r"\{\{\s*(\w+)\s*\}\}")


@dataclass(frozen=True)
class PromptSpec:
    name: str
    model: str
    max_tokens: int
    tools: list[str]
    version: str
    body: str

    def render(self, variables: dict[str, Any] | None = None) -> str:
        if not variables:
            return self.body

        def _replace(match: re.Match[str]) -> str:
            key = match.group(1)
            if key not in variables:
                return match.group(0)
            return str(variables[key])

        return _PLACEHOLDER_RE.sub(_replace, self.body)


def load_prompt(agent_name: str, prompts_dir: Path | None = None) -> PromptSpec:
    base = prompts_dir or PROMPTS_DIR
    path = base / f"{agent_name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")

    raw = path.read_text(encoding="utf-8")
    match = _FRONTMATTER_RE.match(raw)
    if not match:
        raise ValueError(f"Prompt file {path} is missing frontmatter")

    meta = yaml.safe_load(match.group(1)) or {}
    body = match.group(2).strip()

    return PromptSpec(
        name=str(meta.get("name", agent_name)),
        model=str(meta.get("model", "claude-opus-4-7")),
        max_tokens=int(meta.get("max_tokens", 4096)),
        tools=list(meta.get("tools", []) or []),
        version=str(meta.get("version", "0.1")),
        body=body,
    )
