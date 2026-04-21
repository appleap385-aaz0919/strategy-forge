"use client";

import type { SessionEvent } from "@/hooks/use-sse";
import { Check, CircleDot } from "@/components/icons";

type RewindTarget =
  | "team1_complete"
  | "team2_complete"
  | "team3_complete"
  | "team4_complete";

type Stage = {
  key: string;
  label: string;
  short: string;
  activeStates: string[];
  doneStates: string[];
  rewindTarget?: RewindTarget;
};

const STAGES: Stage[] = [
  {
    key: "team1",
    label: "요구사항",
    short: "T1",
    activeStates: ["initiated", "team1_intake", "team1_awaiting_user"],
    doneStates: [
      "team1_complete",
      "team2_analysis",
      "team2_validation",
      "team2_rework",
      "team2_complete",
      "team3_feasibility",
      "team3_validation",
      "team3_rework",
      "team3_complete",
      "team4_debate",
      "team4_validation",
      "team4_rework",
      "team4_complete",
      "team5_reporting",
      "completed",
    ],
    rewindTarget: "team1_complete",
  },
  {
    key: "team2",
    label: "시장성",
    short: "T2",
    activeStates: ["team2_analysis", "team2_validation", "team2_rework"],
    doneStates: [
      "team2_complete",
      "team3_feasibility",
      "team3_validation",
      "team3_rework",
      "team3_complete",
      "team4_debate",
      "team4_validation",
      "team4_rework",
      "team4_complete",
      "team5_reporting",
      "completed",
    ],
    rewindTarget: "team2_complete",
  },
  {
    key: "team3",
    label: "사업성",
    short: "T3",
    activeStates: ["team3_feasibility", "team3_validation", "team3_rework"],
    doneStates: [
      "team3_complete",
      "team4_debate",
      "team4_validation",
      "team4_rework",
      "team4_complete",
      "team5_reporting",
      "completed",
    ],
    rewindTarget: "team3_complete",
  },
  {
    key: "team4",
    label: "전략 토론",
    short: "T4",
    activeStates: ["team4_debate", "team4_validation", "team4_rework"],
    doneStates: ["team4_complete", "team5_reporting", "completed"],
    rewindTarget: "team4_complete",
  },
  {
    key: "team5",
    label: "최종 보고서",
    short: "T5",
    activeStates: ["team5_reporting"],
    doneStates: ["completed"],
  },
];

function stageStatus(
  stage: Stage,
  state: string,
): "pending" | "active" | "done" {
  if (stage.doneStates.includes(state)) return "done";
  if (stage.activeStates.includes(state)) return "active";
  return "pending";
}

// Which stage was the session aborted/failed at? Derived from the
// ``session_aborted`` event payload's ``reason`` field, falling back to
// the set of producer agents that actually ran.
function inferAbortedStage(events: SessionEvent[]): string | null {
  const abortEvt = [...events]
    .reverse()
    .find((e) => e.type === "session_aborted");
  const reason = String(abortEvt?.payload?.reason ?? "");
  if (reason.includes("team2")) return "team2";
  if (reason.includes("team3")) return "team3";
  if (reason.includes("team4")) return "team4";
  if (reason.includes("team5")) return "team5";
  // Fallback: last agent_started before the abort.
  const agents = events
    .filter((e) => e.type === "agent_started")
    .map((e) => String(e.payload.agent ?? ""));
  if (agents.some((a) => a.startsWith("Team5"))) return "team5";
  if (agents.some((a) => a.startsWith("Team4"))) return "team4";
  if (agents.some((a) => a.startsWith("Team3"))) return "team3";
  if (agents.some((a) => a.startsWith("Team2"))) return "team2";
  if (agents.some((a) => a.startsWith("Team1"))) return "team1";
  return null;
}

const STAGE_ORDER = ["team1", "team2", "team3", "team4", "team5"];

const IN_PROGRESS = new Set([
  "team1_intake",
  "team2_analysis",
  "team2_validation",
  "team2_rework",
  "team3_feasibility",
  "team3_validation",
  "team3_rework",
  "team4_debate",
  "team4_validation",
  "team4_rework",
  "team5_reporting",
]);

export function PipelineStepper({
  state,
  events,
  onRewind,
}: {
  state: string;
  events: SessionEvent[];
  onRewind?: (target: RewindTarget, label: string) => void;
}) {
  const aborted = state === "aborted";
  const failed = state === "failed";
  const inProgress = IN_PROGRESS.has(state);
  const abortedStage = aborted || failed ? inferAbortedStage(events) : null;

  const lastAgentEvent = [...events]
    .reverse()
    .find((e) => e.type === "agent_started");
  const currentAgent = lastAgentEvent
    ? String(lastAgentEvent.payload.agent ?? "")
    : null;

  // Allow rewind anytime the handler is wired — including in-progress.
  // The backend aborts the orphaned task gracefully so users can escape
  // stuck pipelines.
  const canRewind = !!onRewind;

  return (
    <div className="sf-card">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h3 className="font-display text-sm font-semibold text-ink-900">
            파이프라인
          </h3>
          {canRewind && !inProgress && (
            <p className="text-[11px] text-ink-500">
              완료된 단계를 클릭하면 해당 지점으로 되돌아갑니다.
            </p>
          )}
          {canRewind && inProgress && (
            <p className="text-[11px] text-warning-700">
              실행 중 — 완료된 단계를 클릭하면 현재 작업을 중단하고 되돌립니다.
            </p>
          )}
        </div>
        {currentAgent && !aborted && !failed && (
          <span className="sf-pill-brand animate-pulse">
            <span className="h-1.5 w-1.5 rounded-full bg-brand-600" />
            {currentAgent}
          </span>
        )}
        {(aborted || failed) && (
          <span className="sf-pill-danger">
            {aborted ? "중단됨" : "실패"}
          </span>
        )}
      </div>

      <ol className="relative flex flex-col gap-5 md:flex-row md:gap-0">
        <div
          className="absolute left-4 bottom-4 top-4 w-px bg-ink-200 md:left-5 md:right-5 md:bottom-auto md:top-5 md:h-px md:w-auto"
          aria-hidden="true"
        />

        {STAGES.map((s) => {
          let status = stageStatus(s, state);
          // When aborted/failed, the raw state maps to "pending" for every
          // stage — but the user needs to see which stages actually ran.
          // Override using the inferred abort stage: everything before it is
          // "done", the abort stage itself is "failed", and later stages
          // remain "pending".
          let failedAtThisStage = false;
          if (abortedStage) {
            const abortIdx = STAGE_ORDER.indexOf(abortedStage);
            const thisIdx = STAGE_ORDER.indexOf(s.key);
            if (thisIdx < abortIdx) status = "done";
            else if (thisIdx === abortIdx) failedAtThisStage = true;
            else status = "pending";
          }
          const colorClass = failedAtThisStage
            ? "bg-danger-500 border-danger-500 text-white"
            : status === "done"
              ? "bg-success-500 border-success-500 text-white"
              : status === "active"
                ? "bg-brand-700 border-brand-700 text-white"
                : "bg-white border-ink-300 text-ink-400";

          const clickable =
            canRewind && status === "done" && !!s.rewindTarget;

          return (
            <li
              key={s.key}
              className="relative flex flex-1 items-center gap-3 md:flex-col md:items-center md:gap-2"
            >
              {clickable ? (
                <button
                  type="button"
                  onClick={() => onRewind!(s.rewindTarget!, s.label)}
                  title={`${s.label}로 되돌리기`}
                  className={`relative z-10 flex h-9 w-9 flex-none cursor-pointer items-center justify-center rounded-full border-2 transition-all hover:scale-110 hover:shadow-md hover:ring-4 hover:ring-brand-300/30 ${colorClass}`}
                >
                  <Check className="h-4 w-4" />
                </button>
              ) : (
                <span
                  className={`relative z-10 flex h-9 w-9 flex-none items-center justify-center rounded-full border-2 transition-all ${colorClass}`}
                >
                  {failedAtThisStage ? (
                    <span className="text-sm font-bold">!</span>
                  ) : status === "done" ? (
                    <Check className="h-4 w-4" />
                  ) : status === "active" ? (
                    <CircleDot className="h-4 w-4" />
                  ) : (
                    <span className="text-xs font-semibold">{s.short}</span>
                  )}
                  {status === "active" && (
                    <span className="absolute inset-0 animate-ping rounded-full bg-brand-700/30" />
                  )}
                </span>
              )}
              <div className="min-w-0 flex-1 md:flex-none md:text-center">
                <div
                  className={`text-xs font-semibold ${
                    status === "pending" ? "text-ink-400" : "text-ink-900"
                  }`}
                >
                  {s.label}
                </div>
                <div className="text-[10px] uppercase tracking-wider text-ink-400 md:hidden">
                  {s.short}
                </div>
              </div>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
