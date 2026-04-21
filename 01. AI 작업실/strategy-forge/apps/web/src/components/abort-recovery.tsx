"use client";

import { useState } from "react";
import { api, type SessionDetail } from "@/lib/api";
import { AlertTriangle, RefreshCcw } from "@/components/icons";

type Props = {
  detail: SessionDetail;
  onRecovered: (updated: SessionDetail) => void;
};

const ACTIONS = [
  {
    key: "restart",
    label: "재시작",
    description: "마지막 성공 단계부터 재실행. 이전 산출물 보존.",
    tone: "brand",
  },
  {
    key: "redesign",
    label: "재설계",
    description: "Team 1(요구사항)부터 다시. 질문에 새로 답변.",
    tone: "ink",
  },
] as const;

export function AbortRecovery({ detail, onRecovered }: Props) {
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function run(action: "restart" | "redesign") {
    setBusy(action);
    setError(null);
    try {
      const updated = await api.recover(detail.id, action);
      onRecovered(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(null);
    }
  }

  const aborted = detail.state === "aborted";

  return (
    <section className="overflow-hidden rounded-xl border-2 border-danger-300 bg-white shadow-sm">
      <div className="flex items-start gap-3 border-b border-danger-200 bg-danger-50 px-5 py-4">
        <span className="flex h-10 w-10 flex-none items-center justify-center rounded-lg bg-danger-500 text-white">
          <AlertTriangle className="h-5 w-5" />
        </span>
        <div>
          <h2 className="font-display text-base font-bold text-danger-900">
            {aborted ? "세션이 중단되었습니다" : "세션이 실패했습니다"}
          </h2>
          <p className="mt-0.5 text-sm text-danger-700">
            3회 반려 한도 초과, 비용 상한 도달, 또는 파이프라인 오류로 종료됨.
          </p>
        </div>
      </div>

      <div className="space-y-4 p-5">
        {detail.validations.length > 0 && (
          <details className="group rounded-lg border border-ink-200 bg-ink-50 p-3 text-xs" open>
            <summary className="flex cursor-pointer items-center justify-between font-semibold text-ink-800">
              <span>누적 반려 사유 ({detail.validations.length})</span>
              <span className="text-ink-400 transition group-open:rotate-180">▾</span>
            </summary>
            <ul className="mt-2 space-y-1.5">
              {detail.validations.slice(-3).map((v) => (
                <li key={v.id} className="flex items-start gap-2 rounded-md bg-white px-2 py-1.5">
                  <span className="sf-pill-muted font-mono">
                    {v.total_score}/100
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="font-mono text-ink-800">
                      {v.target_agent} · attempt {v.target_attempt}
                    </div>
                    {v.must_fix_top3.length > 0 && (
                      <div className="mt-0.5 truncate text-[11px] text-ink-600">
                        {v.must_fix_top3[0]}
                      </div>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </details>
        )}

        <div className="grid gap-3 sm:grid-cols-2">
          {ACTIONS.map((a) => (
            <button
              key={a.key}
              type="button"
              onClick={() => run(a.key)}
              disabled={busy !== null}
              className={`group cursor-pointer rounded-xl border px-4 py-3 text-left transition-all disabled:opacity-60 ${
                a.tone === "brand"
                  ? "border-brand-300 bg-white hover:border-brand-500 hover:bg-brand-50 hover:shadow-md"
                  : "border-ink-200 bg-white hover:border-ink-300 hover:bg-ink-50"
              }`}
            >
              <div className="flex items-center gap-2">
                <RefreshCcw className={`h-4 w-4 ${busy === a.key ? "animate-spin" : ""} ${a.tone === "brand" ? "text-brand-700" : "text-ink-600"}`} />
                <span className="font-display text-sm font-semibold text-ink-900">
                  {busy === a.key ? "실행 중..." : a.label}
                </span>
              </div>
              <div className="mt-1 text-xs text-ink-600">{a.description}</div>
            </button>
          ))}
        </div>

        {error && (
          <div className="rounded-lg border border-danger-200 bg-danger-50 p-2.5 text-xs text-danger-700">
            {error}
          </div>
        )}

        <div className="flex items-center justify-between border-t border-ink-100 pt-3 text-xs text-ink-500">
          <span>또는 새로 시작하기:</span>
          <div className="flex items-center gap-2">
            <a href="/sessions/new" className="text-brand-700 hover:underline">
              새 세션
            </a>
            <span>·</span>
            <a href="/" className="text-brand-700 hover:underline">
              대시보드
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
