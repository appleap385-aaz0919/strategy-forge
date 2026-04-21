"use client";

import { useEffect, useRef, useState } from "react";

export type SessionEvent = {
  id: number;
  type: string;
  session_id: string;
  payload: Record<string, unknown>;
  created_at: string;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

/**
 * Subscribe to /sessions/{id}/events via EventSource. Reconnects
 * automatically with Last-Event-ID so missed events are replayed.
 */
export function useSessionEvents(sessionId: string | null) {
  const [events, setEvents] = useState<SessionEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const lastIdRef = useRef<number>(0);

  useEffect(() => {
    if (!sessionId) return;

    let cancelled = false;
    let es: EventSource | null = null;
    let retryTimer: ReturnType<typeof setTimeout> | null = null;

    function connect() {
      if (cancelled) return;
      const url = new URL(`${API_BASE}/sessions/${sessionId}/events`);
      if (lastIdRef.current > 0) {
        url.searchParams.set("last_event_id", String(lastIdRef.current));
      }
      // Browser's built-in Last-Event-ID header only works on native reconnects.
      // We additionally pass the query-string so the first request after a
      // remount resumes from the last seen id.
      es = new EventSource(url.toString(), { withCredentials: true });

      es.onopen = () => {
        setConnected(true);
        setError(null);
      };

      const handler = (raw: MessageEvent) => {
        try {
          const data = JSON.parse(raw.data) as SessionEvent;
          lastIdRef.current = Math.max(lastIdRef.current, data.id);
          setEvents((prev) => [...prev, data]);
        } catch (err) {
          console.warn("SSE parse error", err);
        }
      };

      // Named events (FastAPI sse-starlette sets the event name per envelope).
      for (const t of [
        "state_changed",
        "agent_started",
        "agent_completed",
        "validation_result",
        "rework_required",
        "session_completed",
        "session_aborted",
        "error",
      ] as const) {
        es.addEventListener(t, handler as EventListener);
      }
      // Fallback unnamed "message" events.
      es.onmessage = handler;

      es.onerror = () => {
        setConnected(false);
        setError("SSE connection dropped — retrying...");
        es?.close();
        if (!cancelled) {
          retryTimer = setTimeout(connect, 2000);
        }
      };
    }

    connect();

    return () => {
      cancelled = true;
      if (retryTimer) clearTimeout(retryTimer);
      es?.close();
    };
  }, [sessionId]);

  return { events, connected, error };
}
