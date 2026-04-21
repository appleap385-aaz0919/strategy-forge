"""In-memory async pub/sub for live event streaming.

One ``asyncio.Queue`` per subscriber; the publisher fan-outs to every queue.
Persistence goes through :func:`persist_and_publish` which writes the row
to ``session_events`` first so SSE clients can replay via Last-Event-ID.
"""
from __future__ import annotations

import asyncio
from collections import defaultdict
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.events.types import Event, EventEnvelope
from strategy_forge.models.session import SessionEvent


class EventBus:
    """Process-local pub/sub keyed by session_id."""

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[EventEnvelope]]] = defaultdict(set)
        self._lock = asyncio.Lock()

    async def publish(self, envelope: EventEnvelope) -> None:
        async with self._lock:
            queues = list(self._subscribers.get(envelope.session_id, ()))
        for q in queues:
            # Never block the publisher; drop on a full queue.
            try:
                q.put_nowait(envelope)
            except asyncio.QueueFull:
                pass

    @asynccontextmanager
    async def subscribe(self, session_id: str) -> AsyncIterator[asyncio.Queue[EventEnvelope]]:
        queue: asyncio.Queue[EventEnvelope] = asyncio.Queue(maxsize=1024)
        async with self._lock:
            self._subscribers[session_id].add(queue)
        try:
            yield queue
        finally:
            async with self._lock:
                self._subscribers[session_id].discard(queue)


_bus: EventBus | None = None


def get_bus() -> EventBus:
    global _bus
    if _bus is None:
        _bus = EventBus()
    return _bus


async def persist_and_publish(
    db: AsyncSession,
    *,
    event: Event,
) -> EventEnvelope:
    """Insert a SessionEvent row + publish to the in-memory bus.

    The caller is responsible for committing the DB transaction.
    """
    row = SessionEvent(
        session_id=event.session_id,
        event_type=event.type,
        payload=event.payload,
    )
    db.add(row)
    await db.flush()  # assign id + created_at

    envelope = EventEnvelope(
        id=row.id,
        type=event.type,
        session_id=event.session_id,
        payload=event.payload,
        created_at=row.created_at,
    )
    await get_bus().publish(envelope)
    return envelope


def publish_only(
    *,
    id: int,
    event: Event,
    payload: dict[str, Any] | None = None,
    created_at: Any,
) -> EventEnvelope:
    """Build an envelope from an existing SessionEvent row (for replay)."""
    return EventEnvelope(
        id=id,
        type=event.type,
        session_id=event.session_id,
        payload=payload if payload is not None else event.payload,
        created_at=created_at,
    )
