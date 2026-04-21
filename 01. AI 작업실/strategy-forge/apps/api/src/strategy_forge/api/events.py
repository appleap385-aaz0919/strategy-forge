"""Server-Sent Events endpoint.

Flow:
1. Validate session ownership (same anon cookie).
2. Replay any persisted events with id > Last-Event-ID.
3. Subscribe to the live bus for new events.
4. Emit a periodic keep-alive comment so proxies don't close the stream.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from strategy_forge.db.session import get_session as get_db
from strategy_forge.events.bus import get_bus
from strategy_forge.events.types import EventEnvelope
from strategy_forge.models.session import Session, SessionEvent

router = APIRouter(prefix="/sessions", tags=["events"])

KEEPALIVE_SECS = 15


async def _load_session(db: AsyncSession, session_id: str, anon_user_id: str) -> Session:
    res = await db.execute(select(Session).where(Session.id == session_id))
    session = res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="session not found")
    if session.anon_user_id != anon_user_id:
        raise HTTPException(status_code=403, detail="forbidden")
    return session


def _envelope_to_sse(env: EventEnvelope) -> dict[str, Any]:
    return {
        "id": str(env.id),
        "event": env.type,
        "data": json.dumps(
            {
                "id": env.id,
                "type": env.type,
                "session_id": env.session_id,
                "payload": env.payload,
                "created_at": env.created_at.isoformat(),
            },
            ensure_ascii=False,
        ),
    }


@router.get("/{session_id}/events")
async def stream_events(
    session_id: str,
    request: Request,
    sf_anon_id: str | None = Cookie(default=None),
    last_event_id: str | None = None,
    db: AsyncSession = Depends(get_db),
):
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    await _load_session(db, session_id, sf_anon_id)

    # Also honour the standard header.
    hdr = request.headers.get("last-event-id")
    if hdr:
        last_event_id = hdr

    try:
        last_id = int(last_event_id) if last_event_id else 0
    except ValueError:
        last_id = 0

    bus = get_bus()

    async def gen():
        # Subscribe BEFORE replay to close the race window where events are
        # published between the DB query and the subscribe(). Live events
        # that duplicate replayed rows are filtered via ``replayed_max``.
        async with bus.subscribe(session_id) as queue:
            # 1. Replay persisted events newer than last_id.
            #    Skip internal-only audit types (e.g. ``state_noop``) that
            #    are written to the DB for debugging but are not part of the
            #    public EventEnvelope Literal schema — otherwise pydantic
            #    raises ValidationError and kills the whole SSE stream.
            stmt = (
                select(SessionEvent)
                .where(
                    SessionEvent.session_id == session_id,
                    SessionEvent.id > last_id,
                    SessionEvent.event_type != "state_noop",
                )
                .order_by(SessionEvent.id.asc())
            )
            res = await db.execute(stmt)
            replayed_max = last_id
            for row in res.scalars():
                try:
                    env = EventEnvelope(
                        id=row.id,
                        type=row.event_type,  # type: ignore[arg-type]
                        session_id=row.session_id,
                        payload=row.payload,
                        created_at=row.created_at,
                    )
                except Exception:
                    # Unknown/legacy event type — advance cursor but skip.
                    replayed_max = max(replayed_max, row.id)
                    continue
                replayed_max = max(replayed_max, row.id)
                yield _envelope_to_sse(env)

            # 2. Drain live events received during replay (already dedup'd
            # against replayed_max), then switch to normal live streaming.
            while True:
                if await request.is_disconnected():
                    break
                try:
                    env = await asyncio.wait_for(queue.get(), timeout=KEEPALIVE_SECS)
                except asyncio.TimeoutError:
                    yield {"comment": "keepalive"}
                    continue
                if env.id <= replayed_max:
                    continue  # already sent via replay
                replayed_max = max(replayed_max, env.id)
                yield _envelope_to_sse(env)

    return EventSourceResponse(gen())
