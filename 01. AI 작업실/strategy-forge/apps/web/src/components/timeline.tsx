"use client";

import { SessionEvent } from "@/hooks/use-sse";

type Stage = {
  key: string;
  label: string;
  activeStates: string[];
  doneStates: string[];
};

const STAGES: Stage[] = [
  {
    key: "team1",
    label: "Team 1 · 요구사항",
    activeStates: ["team1_intake", "team1_awaiting_user"],
    doneStates: ["team1_complete", "team2_analysis", "team2_validation", "team2_rework", "team2_complete", "completed"],
  },
  {
    key: "team2",
    label: "Team 2 · 시장성 분석",
    activeStates: ["team2_analysis", "team2_validation", "team2_rework"],
    doneStates: [
      "team2_complete",
      "team3_feasibility",
      "team3_validation",
      "team3_rework",
      "team3_complete",
      "completed",
    ],
  },
  {
    key: "team3",
    label: "Team 3 · 사업성 검토",
    activeStates: ["team3_feasibility", "team3_validation", "team3_rework"],
    doneStates: [
      "team3_complete",
      "team4_debate",
      "team4_validation",
      "team4_rework",
      "team4_complete",
      "completed",
    ],
  },
  {
    key: "team4",
    label: "Team 4 · 전략 토론",
    activeStates: ["team4_debate", "team4_validation", "team4_rework"],
    doneStates: ["team4_complete", "team5_reporting", "completed"],
  },
  {
    key: "team5",
    label: "Team 5 · 최종 보고서",
    activeStates: ["team5_reporting"],
    doneStates: ["completed"],
  },
];

function stageStatus(stage: Stage, state: string): "pending" | "active" | "done" {
  if (stage.doneStates.includes(state)) return "done";
  if (stage.activeStates.includes(state)) return "active";
  return "pending";
}

type Props = {
  state: string;
  events: SessionEvent[];
};

export function Timeline({ state, events }: Props) {
  const aborted = state === "aborted";
  const failed = state === "failed";

  const lastAgentEvent = [...events]
    .reverse()
    .find((e) => e.type === "agent_started");
  const currentAgent = lastAgentEvent
    ? String(lastAgentEvent.payload.agent ?? "")
    : null;

  return (
    <ol className="space-y-3">
      {STAGES.map((s) => {
        const status = stageStatus(s, state);
        return (
          <li key={s.key} className="flex items-start gap-3">
            <span
              className={`mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-xs font-medium ${
                status === "done"
                  ? "bg-emerald-500 text-white"
                  : status === "active"
                    ? "bg-brand-600 text-white"
                    : "bg-slate-200 text-slate-500"
              }`}
            >
              {status === "done" ? "✓" : status === "active" ? "●" : "○"}
            </span>
            <div className="flex-1">
              <div className="flex items-center gap-2">
                <span
                  className={`text-sm font-medium ${
                    status === "pending" ? "text-slate-400" : "text-slate-800"
                  }`}
                >
                  {s.label}
                </span>
                {status === "active" && currentAgent && (
                  <span className="rounded bg-brand-50 px-2 py-0.5 text-[10px] font-medium text-brand-700">
                    {currentAgent} 실행 중
                  </span>
                )}
              </div>
            </div>
          </li>
        );
      })}
      {(aborted || failed) && (
        <li className="text-sm font-medium text-red-600">
          {aborted ? "⚠ 세션 중단됨" : "⚠ 세션 실패"}
        </li>
      )}
    </ol>
  );
}
