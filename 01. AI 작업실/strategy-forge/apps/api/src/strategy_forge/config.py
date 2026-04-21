"""Application configuration loaded from environment variables."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from .env or environment."""

    model_config = SettingsConfigDict(
        env_file=(
            Path(__file__).resolve().parents[4] / ".env",
            Path(__file__).resolve().parents[3] / ".env",
        ),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # App
    app_name: str = "StrategyForge"
    app_env: Literal["development", "staging", "production"] = "development"
    log_level: str = "INFO"
    api_host: str = "127.0.0.1"
    api_port: int = 8000
    web_port: int = 3000

    # Anthropic
    anthropic_api_key: str = Field(default="")
    model_opus: str = "claude-opus-4-7"
    model_sonnet: str = "claude-sonnet-4-6"
    model_haiku: str = "claude-haiku-4-5-20251001"
    default_model: str = "claude-opus-4-7"

    # Mock mode (legacy flag — kept for backward compat)
    llm_mock: bool = True

    # Explicit backend selector (takes precedence over llm_mock when set)
    #   mock   — canned fixture responses (zero cost, ~3 min E2E)
    #   api    — Anthropic API with ANTHROPIC_API_KEY
    #   bridge — Node.js OAuth bridge at claude_bridge_url (Claude Code subscription)
    llm_backend: Literal["mock", "api", "bridge"] | None = None
    claude_bridge_url: str = "http://127.0.0.1:8001"

    # Database
    database_url: str = "sqlite+aiosqlite:///./storage/strategy_forge.db"

    # Event bus / storage
    event_bus: Literal["memory", "redis"] = "memory"
    redis_url: str | None = None
    storage_backend: Literal["local", "minio"] = "local"
    storage_local_path: str = "./storage/artifacts"

    # Session limits
    session_cost_limit_usd: float = 30.0
    session_timeout_sec: int = 3600
    # Validator pass threshold (0-100).
    # 90 = near-perfect, unrealistic for single-pass LLM output (especially
    # Bridge mode without web_search). 75 is strict but reachable within the
    # 3-attempt rework loop. Override via env: VALIDATION_THRESHOLD=90
    validation_threshold: int = 75
    max_rework_attempts: int = 3
    max_debate_rounds: int = 5
    debate_early_exit_score: int = 90


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
