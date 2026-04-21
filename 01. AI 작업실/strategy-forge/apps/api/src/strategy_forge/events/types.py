"""Typed session events.

Every event that drives the UI timeline is persisted to ``session_events``
AND pushed through the in-memory bus for live SSE clients.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

EventType = Literal[
    "state_changed",
    "agent_started",
    "agent_completed",
    "validation_result",
    "rework_required",
    "session_completed",
    "session_aborted",
    "error",
]


class Event(BaseModel):
    """Payload-carrying event (what the orchestrator publishes)."""

    type: EventType
    session_id: str
    payload: dict[str, Any] = Field(default_factory=dict)


class EventEnvelope(BaseModel):
    """Wrapper with sequence id + timestamp (returned to clients)."""

    id: int
    type: EventType
    session_id: str
    payload: dict[str, Any]
    created_at: datetime
