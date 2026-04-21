"use client";

import { useCallback, useEffect, useState } from "react";
import { api, type CostSummary } from "@/lib/api";
import { Coins } from "@/components/icons";

export function CostDashboard({
  sessionId,
  refreshKey,
}: {
  sessionId: string;
  refreshKey?: number;
}) {
  const [data, setData] = useState<CostSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api
      .getCost(sessionId)
      .then(setData)
      .catch((err) =>
        setError(err instanceof Error ? err.message : String(err)),
      );
  }, [sessionId]);

  useEffect(() => {
    load();
  }, [load, refreshKey]);

  if (error) {
    return (
      <div className="rounded-lg border border-danger-200 bg-danger-50 p-3 text-xs text-danger-700">
        {error}
      </div>
    );
  }
  if (!data) {
    return <div className="sf-skeleton h-28" />;
  }

  const pct = data.usage_pct;
  const barColor =
    pct >= 90
      ? "bg-danger-500"
      : pct >= 70
        ? "bg-warning-500"
        : "bg-brand-600";

  return (
    <div className="sf-card">
      <div className="mb-3 flex items-center gap-2">
        <Coins className="h-4 w-4 text-brand-700" />
        <h3 className="font-display text-sm font-semibold text-ink-900">
          비용 · 사용량
        </h3>
      </div>

      <div>
        <div className="flex items-baseline justify-between">
          <span className="font-display text-2xl font-bold text-ink-900">
            ${data.total_cost_usd.toFixed(4)}
          </span>
          <span className="text-xs text-ink-500">
            / ${data.limit_usd.toFixed(2)}{" "}
            <span className="font-mono">({pct.toFixed(1)}%)</span>
          </span>
        </div>
        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-ink-100">
          <div
            className={`h-2 rounded-full transition-all ${barColor}`}
            style={{ width: `${Math.min(100, pct)}%` }}
          />
        </div>
      </div>

      <dl className="mt-3 grid grid-cols-2 gap-2 border-t border-ink-100 pt-3 text-xs">
        <div>
          <dt className="text-ink-500">입력 토큰</dt>
          <dd className="font-mono font-semibold text-ink-800">
            {data.total_input_tokens.toLocaleString()}
          </dd>
        </div>
        <div>
          <dt className="text-ink-500">출력 토큰</dt>
          <dd className="font-mono font-semibold text-ink-800">
            {data.total_output_tokens.toLocaleString()}
          </dd>
        </div>
      </dl>

      {data.by_agent.length > 0 && (
        <details className="group mt-3" open>
          <summary className="flex cursor-pointer items-center justify-between text-xs font-medium text-ink-600">
            <span>에이전트별 내역 ({data.by_agent.length})</span>
            <span className="text-ink-400 transition group-open:rotate-180">
              ▾
            </span>
          </summary>
          <div className="mt-2 overflow-hidden rounded-md border border-ink-100">
            <table className="w-full text-[11px]">
              <thead className="bg-ink-50 text-ink-500">
                <tr>
                  <th className="px-2 py-1.5 text-left font-medium">Agent</th>
                  <th className="px-2 py-1.5 text-right font-medium">Calls</th>
                  <th className="px-2 py-1.5 text-right font-medium">In/Out</th>
                  <th className="px-2 py-1.5 text-right font-medium">Cost</th>
                </tr>
              </thead>
              <tbody>
                {data.by_agent.map((a) => (
                  <tr key={a.agent_name} className="border-t border-ink-100">
                    <td className="px-2 py-1 font-mono text-ink-800">
                      {a.agent_name}
                    </td>
                    <td className="px-2 py-1 text-right font-mono">
                      {a.calls}
                    </td>
                    <td className="px-2 py-1 text-right font-mono text-ink-600">
                      {a.input_tokens}/{a.output_tokens}
                    </td>
                    <td className="px-2 py-1 text-right font-mono font-semibold text-ink-900">
                      ${a.cost_usd.toFixed(4)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </div>
  );
}
