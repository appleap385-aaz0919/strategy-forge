"""Unit tests for prompt file loader."""
from __future__ import annotations

from pathlib import Path

import pytest

from strategy_forge.agents.prompts_loader import load_prompt


def test_load_hello_prompt() -> None:
    spec = load_prompt("Hello")
    assert spec.name == "Hello"
    assert spec.model.startswith("claude-")
    assert spec.max_tokens > 0
    assert "{{language_instruction}}" in spec.body


def test_render_substitutes_placeholders() -> None:
    spec = load_prompt("Hello")
    rendered = spec.render({"language_instruction": "Write in English.", "locale": "en"})
    assert "{{language_instruction}}" not in rendered
    assert "Write in English." in rendered
    assert "en" in rendered


def test_missing_prompt_raises(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_prompt("__does_not_exist__", prompts_dir=tmp_path)
