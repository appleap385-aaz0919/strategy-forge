"""Unit tests for the LLM backend router (mock / api / bridge selector).

These don't hit the real bridge — we just verify the resolver picks the
right backend for each env combination.
"""
from __future__ import annotations

import pytest

from strategy_forge.config import get_settings


def _reset_settings(monkeypatch: pytest.MonkeyPatch, **env: str) -> None:
    """Apply env overrides and rebuild Settings ignoring the on-disk .env file.

    pydantic-settings would otherwise pick up values from a developer's real
    ``.env`` (e.g. ANTHROPIC_API_KEY), making these tests order-dependent
    and env-dependent. We monkey-patch ``get_settings`` to return a
    freshly built Settings with ``_env_file=None`` instead.
    """
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    for k in ("LLM_BACKEND", "LLM_MOCK", "ANTHROPIC_API_KEY"):
        if k not in env:
            monkeypatch.delenv(k, raising=False)

    from strategy_forge.config import Settings
    import strategy_forge.config as config_mod
    import strategy_forge.llm.client as client_mod

    fresh = Settings(_env_file=None)  # type: ignore[call-arg]

    def _patched_get_settings() -> Settings:
        return fresh

    monkeypatch.setattr(config_mod, "get_settings", _patched_get_settings)
    monkeypatch.setattr(client_mod, "get_settings", _patched_get_settings)


@pytest.mark.unit
def test_resolver_defaults_to_mock_when_nothing_set(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _reset_settings(monkeypatch)
    from strategy_forge.llm.client import _resolve_backend

    assert _resolve_backend() == "mock"


@pytest.mark.unit
def test_resolver_respects_explicit_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    _reset_settings(monkeypatch, LLM_BACKEND="bridge")
    from strategy_forge.llm.client import _resolve_backend

    assert _resolve_backend() == "bridge"


@pytest.mark.unit
def test_resolver_explicit_backend_overrides_legacy_mock_flag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _reset_settings(monkeypatch, LLM_BACKEND="bridge", LLM_MOCK="true")
    from strategy_forge.llm.client import _resolve_backend

    assert _resolve_backend() == "bridge"


@pytest.mark.unit
def test_resolver_legacy_mock_true_still_works(monkeypatch: pytest.MonkeyPatch) -> None:
    _reset_settings(monkeypatch, LLM_MOCK="true")
    from strategy_forge.llm.client import _resolve_backend

    assert _resolve_backend() == "mock"


@pytest.mark.unit
def test_resolver_mock_false_without_api_key_falls_back_to_mock(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _reset_settings(monkeypatch, LLM_MOCK="false")
    from strategy_forge.llm.client import _resolve_backend

    # Fail-safe: avoid accidental production calls when no key is set.
    assert _resolve_backend() == "mock"


@pytest.mark.unit
def test_resolver_mock_false_with_api_key_uses_api(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _reset_settings(monkeypatch, LLM_MOCK="false", ANTHROPIC_API_KEY="sk-test")
    from strategy_forge.llm.client import _resolve_backend

    assert _resolve_backend() == "api"


@pytest.mark.unit
def test_settings_exposes_bridge_url_default() -> None:
    from strategy_forge.config import Settings

    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.claude_bridge_url.startswith("http")
    assert "8001" in s.claude_bridge_url
