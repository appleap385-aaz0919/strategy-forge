"use client";

import { useMemo, useState } from "react";
import { Trophy, Users } from "@/components/icons";

type DebateRound = {
  id: string;
  debate_attempt: number;
  round_num: number;
  team_scores: Record<string, number>;
  strategies: Record<
    string,
    {
      summary?: string;
      content_excerpt?: string;
      output_id?: string;
      structured?: Record<string, unknown>;
    }
  >;
  log_md: string | null;
};

const TEAM_META: Record<
  string,
  { label: string; sub: string; tone: string; accent: string; ring: string }
> = {
  Team4_1_Orthodox: {
    label: "Team 4-1",
    sub: "정공법 · Porter / McKinsey",
    tone: "border-brand-200 bg-brand-50",
    accent: "text-brand-800",
    ring: "ring-brand-400",
  },
  Team4_2_Disruptive: {
    label: "Team 4-2",
    sub: "파괴적 혁신 · ERRC / Blue Ocean",
    tone: "border-accent-500/40 bg-accent-50",
    accent: "text-accent-700",
    ring: "ring-accent-500",
  },
  Team4_3_Platform: {
    label: "Team 4-3",
    sub: "플랫폼 · MSP / 네트워크 효과",
    tone: "border-success-300 bg-success-50",
    accent: "text-success-700",
    ring: "ring-success-500",
  },
};

const ROUND_LABELS: Record<number, string> = {
  1: "Round 1 · 발표",
  2: "Round 2 · 상호 비평",
  3: "Round 3 · 방어 & 반론",
  4: "Round 4 · 벤치마킹",
  5: "Round 5 · 재평가",
};

export function DebateViewer({ rounds }: { rounds: DebateRound[] }) {
  const [activeAttempt, setActiveAttempt] = useState<number | null>(null);
  const [activeRound, setActiveRound] = useState<number | null>(null);

  const grouped = useMemo(() => {
    const by: Record<number, DebateRound[]> = {};
    for (const r of rounds) (by[r.debate_attempt] ??= []).push(r);
    return by;
  }, [rounds]);

  const attempts = Object.keys(grouped)
    .map(Number)
    .sort((a, b) => a - b);
  const currentAttempt = activeAttempt ?? attempts[attempts.length - 1];
  const attemptRounds = grouped[currentAttempt] ?? [];
  const currentRound =
    activeRound ?? attemptRounds[attemptRounds.length - 1]?.round_num;
  const roundData = attemptRounds.find((r) => r.round_num === currentRound);

  const lastRound = attemptRounds[attemptRounds.length - 1];
  const winnerTeam = lastRound
    ? Object.entries(lastRound.team_scores).sort((a, b) => b[1] - a[1])[0]?.[0]
    : null;
  const winnerScore =
    winnerTeam && lastRound ? lastRound.team_scores[winnerTeam] : 0;

  if (rounds.length === 0) {
    return (
      <div className="sf-card text-sm text-ink-500">
        아직 토론 라운드가 없습니다.
      </div>
    );
  }

  return (
    <div className="sf-card space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Users className="h-4 w-4 text-brand-700" />
          <h3 className="font-display text-base font-semibold text-ink-900">
            전략 토론
          </h3>
        </div>
        {winnerTeam && (
          <div className="flex items-center gap-2 rounded-lg border border-warning-300 bg-warning-50 px-2.5 py-1">
            <Trophy className="h-3.5 w-3.5 text-warning-700" />
            <span className={`text-xs font-bold ${TEAM_META[winnerTeam]?.accent}`}>
              {TEAM_META[winnerTeam]?.label ?? winnerTeam}
            </span>
            <span className="font-mono text-xs font-semibold text-ink-800">
              {winnerScore}
            </span>
          </div>
        )}
      </div>

      {attempts.length > 1 && (
        <div className="flex items-center gap-2">
          <span className="text-xs text-ink-500">토론 시도</span>
          <div className="inline-flex rounded-lg border border-ink-200 p-0.5">
            {attempts.map((a) => (
              <button
                key={a}
                type="button"
                onClick={() => {
                  setActiveAttempt(a);
                  setActiveRound(null);
                }}
                className={`cursor-pointer rounded-md px-2.5 py-0.5 text-xs font-medium transition ${
                  a === currentAttempt
                    ? "bg-brand-700 text-white"
                    : "text-ink-600 hover:bg-ink-50"
                }`}
              >
                #{a}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className="flex flex-wrap items-center gap-1.5">
        {attemptRounds.map((r) => (
          <button
            key={r.id}
            type="button"
            onClick={() => setActiveRound(r.round_num)}
            className={`cursor-pointer rounded-lg border px-3 py-1.5 text-xs font-medium transition-all ${
              r.round_num === currentRound
                ? "border-brand-500 bg-brand-50 text-brand-800 shadow-sm"
                : "border-ink-200 bg-white text-ink-600 hover:border-ink-300 hover:bg-ink-50"
            }`}
          >
            R{r.round_num}
          </button>
        ))}
      </div>

      {roundData && (
        <>
          <div className="rounded-lg border border-ink-100 bg-ink-50 px-3 py-2.5 text-xs">
            <div className="font-semibold text-ink-800">
              {ROUND_LABELS[roundData.round_num] ??
                `Round ${roundData.round_num}`}
            </div>
            {roundData.log_md && (
              <p className="mt-1 leading-relaxed text-ink-600">
                {roundData.log_md}
              </p>
            )}
          </div>

          <div className="grid gap-3 md:grid-cols-3">
            {Object.entries(TEAM_META).map(([key, meta]) => {
              const score = roundData.team_scores[key] ?? 0;
              const strategy = roundData.strategies[key];
              // Fallback chain: summary → content_excerpt → structured JSON
              // preview → placeholder. Some LLM runs omit one_page_summary;
              // showing raw content is better than an empty card.
              const structuredKeys = strategy?.structured
                ? Object.keys(strategy.structured).slice(0, 4)
                : [];
              const summary =
                (strategy?.summary && strategy.summary.trim()) ||
                (strategy?.content_excerpt &&
                  strategy.content_excerpt.replace(/^#+\s.*$/gm, "").trim().slice(0, 280)) ||
                (structuredKeys.length > 0
                  ? `구조화 키: ${structuredKeys.join(", ")} — LLM이 one_page_summary를 누락`
                  : "(LLM 응답 누락 — 재시도 필요)");
              const isWinner = key === winnerTeam && roundData === lastRound;
              const barColor =
                score >= 90
                  ? "bg-warning-500"
                  : score >= 80
                    ? "bg-brand-500"
                    : score >= 70
                      ? "bg-accent-500"
                      : "bg-ink-300";
              return (
                <div
                  key={key}
                  className={`rounded-xl border-2 ${meta.tone} p-3.5 transition-all ${
                    isWinner ? `ring-2 ring-offset-2 ${meta.ring}` : ""
                  }`}
                >
                  <div className="mb-2 flex items-start justify-between gap-2">
                    <div>
                      <div
                        className={`font-display text-sm font-bold ${meta.accent}`}
                      >
                        {meta.label}
                      </div>
                      <div className="text-[10px] text-ink-500">{meta.sub}</div>
                    </div>
                    <div className="text-right">
                      <div
                        className={`font-display text-lg font-bold ${meta.accent}`}
                      >
                        {score}
                      </div>
                      <div className="text-[10px] text-ink-500">/ 100</div>
                    </div>
                  </div>
                  <div className="mb-2 h-1 w-full rounded-full bg-white/60">
                    <div
                      className={`h-1 rounded-full ${barColor}`}
                      style={{ width: `${Math.min(100, score)}%` }}
                    />
                  </div>
                  <p className="line-clamp-4 text-[11px] leading-relaxed text-ink-700">
                    {summary}
                  </p>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>
  );
}
