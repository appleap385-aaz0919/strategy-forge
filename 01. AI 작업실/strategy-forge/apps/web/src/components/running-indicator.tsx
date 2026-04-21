"use client";

import { useEffect, useMemo, useState } from "react";
import type { SessionEvent } from "@/hooks/use-sse";
import { Clock, Radio } from "@/components/icons";

/**
 * Shows a live "currently running" card with an elapsed-time counter.
 *
 * Logic:
 * - Find the most recent ``agent_started`` event whose matching
 *   ``agent_completed`` has NOT yet arrived.
 * - Use that event's timestamp as t=0.
 * - Tick every second to update the elapsed counter.
 * - Color turns warning at 3 min, danger at 5 min (likely stuck).
 *
 * This gives the user "is it stuck?" visibility without looking at terminals.
 */
export function RunningIndicator({
  events,
  state,
}: {
  events: SessionEvent[];
  state: string;
}) {
  const terminal =
    state === "completed" || state === "aborted" || state === "failed";

  const running = useMemo(() => {
    if (terminal) return null;

    // Walk events to find the most recent (agent, attempt) that started
    // but has no matching terminator yet. Terminators include:
    //   - agent_completed (normal close)
    //   - validation_result (validators emit this instead/alongside)
    //   - rework_required (rejected — loop continues with a new start)
    // Also close ALL opens on session_completed / session_aborted.
    type Open = {
      agent: string;
      attempt: number;
      started_at: string;
      event_index: number;
    };
    const open: Open[] = [];
    events.forEach((e, idx) => {
      if (e.type === "agent_started") {
        const agent = String(e.payload.agent ?? "");
        const attempt = Number(e.payload.attempt ?? 1);
        if (agent) {
          open.push({ agent, attempt, started_at: e.created_at, event_index: idx });
        }
      } else if (
        e.type === "agent_completed" ||
        e.type === "validation_result" ||
        e.type === "rework_required"
      ) {
        const agent = String(
          e.payload.agent ?? e.payload.target_agent ?? "",
        );
        const attempt = Number(e.payload.attempt ?? 1);
        const i = open.findIndex(
          (o) => o.agent === agent && o.attempt === attempt,
        );
        if (i >= 0) open.splice(i, 1);
      } else if (
        e.type === "session_completed" ||
        e.type === "session_aborted"
      ) {
        open.length = 0;
      }
    });
    const candidate = open[open.length - 1];
    if (!candidate) return null;

    // Stale detection: if many newer events have arrived since the
    // unmatched ``agent_started``, the terminator likely happened with a
    // mismatched payload (e.g. a legacy session before validation_result
    // started closing validators). Don't display a multi-hour ghost.
    const newerEvents = events.length - 1 - candidate.event_index;
    if (newerEvents >= 10) return null;

    return candidate;
  }, [events, terminal]);

  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [running]);

  if (!running) return null;

  const startedMs = new Date(running.started_at).getTime();
  const elapsedSec = Math.max(0, Math.floor((now - startedMs) / 1000));
  const mm = Math.floor(elapsedSec / 60);
  const ss = elapsedSec % 60;
  const timeStr = mm > 0 ? `${mm}분 ${ss}초` : `${ss}초`;

  const level =
    elapsedSec >= 300
      ? "danger"
      : elapsedSec >= 180
        ? "warning"
        : "brand";

  const styles = {
    brand: {
      wrap: "border-brand-300 bg-brand-50",
      text: "text-brand-900",
      sub: "text-brand-700",
      dot: "bg-brand-600",
    },
    warning: {
      wrap: "border-warning-300 bg-warning-50",
      text: "text-warning-900",
      sub: "text-warning-700",
      dot: "bg-warning-600",
    },
    danger: {
      wrap: "border-danger-300 bg-danger-50",
      text: "text-danger-900",
      sub: "text-danger-700",
      dot: "bg-danger-600",
    },
  }[level];

  const hint =
    elapsedSec >= 300
      ? "5분 초과 — 멈췄을 가능성이 높습니다. OAuth 만료 또는 SDK 오류 의심."
      : elapsedSec >= 180
        ? "3분 초과 — 응답이 느립니다. 좀 더 기다려보세요."
        : "정상 진행 중";

  return (
    <div
      className={`flex items-center gap-4 rounded-xl border-2 ${styles.wrap} px-5 py-4 shadow-sm`}
    >
      <span
        className={`relative flex h-10 w-10 flex-none items-center justify-center rounded-full ${styles.dot}`}
      >
        <Radio className="h-5 w-5 text-white" />
        <span
          className={`absolute inset-0 animate-ping rounded-full ${styles.dot} opacity-40`}
        />
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className={`font-display text-sm font-bold ${styles.text}`}>
            실행 중
          </span>
          <span className="font-mono text-xs text-ink-600">
            {running.agent} · attempt {running.attempt}
          </span>
        </div>
        <div className={`mt-0.5 text-xs ${styles.sub}`}>{hint}</div>
      </div>
      <div className="flex flex-col items-end">
        <div className="flex items-center gap-1">
          <Clock className={`h-4 w-4 ${styles.sub}`} />
          <span className={`font-mono text-lg font-bold ${styles.text}`}>
            {timeStr}
          </span>
        </div>
        <div className="text-[10px] uppercase tracking-wider text-ink-500">
          elapsed
        </div>
      </div>
    </div>
  );
}
