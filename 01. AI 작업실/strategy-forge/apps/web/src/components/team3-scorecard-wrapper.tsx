"use client";

import { useEffect, useState } from "react";
import { api, type AgentOutputDetail } from "@/lib/api";
import { Scorecard } from "@/components/scorecard";

export function Team3ScorecardWrapper({
  sessionId,
  outputId,
  xlsxHref,
}: {
  sessionId: string;
  outputId: string;
  xlsxHref: string | null;
}) {
  const [detail, setDetail] = useState<AgentOutputDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getOutput(sessionId, outputId)
      .then(setDetail)
      .catch((err) => setError(err instanceof Error ? err.message : String(err)));
  }, [sessionId, outputId]);

  if (error) return <p className="text-xs text-red-600">{error}</p>;
  if (!detail) return <p className="text-xs text-slate-500">스코어카드 로딩 중...</p>;

  const s = (detail.structured ?? {}) as Record<string, unknown>;
  const scorecard = (s.scorecard ?? {}) as Record<string, number>;
  const unitEconomics = (s.unit_economics ?? {}) as Record<string, number>;
  const recommendation = (s.recommendation as string) ?? undefined;
  const killCriteria = (s.kill_criteria as string[]) ?? [];

  return (
    <div className="space-y-3">
      <Scorecard
        scorecard={scorecard}
        recommendation={recommendation}
        unitEconomics={unitEconomics}
        killCriteria={killCriteria}
      />
      {xlsxHref && (
        <a
          href={xlsxHref}
          className="block w-full rounded-md bg-emerald-600 px-4 py-2 text-center text-sm font-medium text-white shadow-sm transition hover:bg-emerald-700"
        >
          📊 재무 모델 XLSX 다운로드
        </a>
      )}
    </div>
  );
}
