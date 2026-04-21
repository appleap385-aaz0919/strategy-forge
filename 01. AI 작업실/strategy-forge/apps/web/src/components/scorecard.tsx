"use client";

import { AlertTriangle, BarChart } from "@/components/icons";

type Scorecard = {
  market_attractiveness?: number;
  profitability?: number;
  growth?: number;
  competitive_edge?: number;
  executability?: number;
  capital_efficiency?: number;
  risk?: number;
  total?: number;
};

type UnitEconomics = {
  arpu_monthly_krw?: number;
  cac_krw?: number;
  ltv_krw?: number;
  ltv_cac_ratio?: number;
  payback_months?: number;
  gross_margin_pct?: number;
};

export function Scorecard({
  scorecard,
  recommendation,
  unitEconomics,
  killCriteria,
}: {
  scorecard: Scorecard;
  recommendation: string | undefined;
  unitEconomics: UnitEconomics;
  killCriteria: string[];
}) {
  const total = scorecard.total ?? 0;
  const verdict =
    total >= 80
      ? "Strong Go"
      : total >= 65
        ? "Go"
        : total >= 50
          ? "Hold / Pivot"
          : "Drop";
  const verdictExplain =
    total >= 80
      ? "매우 매력적 — 즉시 Go. 자원 투입 정당화 명확."
      : total >= 65
        ? "충분히 해볼 만함 — Go. 일부 리스크 관리하며 진행."
        : total >= 50
          ? "보류 또는 피벗 권장 — 핵심 가설 재검증 필요."
          : "드롭 권장 — 현 구조로는 자원 투입 비추천.";
  const bannerGradient =
    total >= 80
      ? "from-success-500 to-success-700"
      : total >= 65
        ? "from-brand-600 to-brand-800"
        : total >= 50
          ? "from-warning-500 to-warning-700"
          : "from-danger-500 to-danger-700";

  const rows: { key: keyof Scorecard; label: string; weight: number }[] = [
    { key: "market_attractiveness", label: "시장 매력도", weight: 20 },
    { key: "profitability", label: "수익성", weight: 20 },
    { key: "growth", label: "성장성", weight: 15 },
    { key: "competitive_edge", label: "경쟁우위", weight: 15 },
    { key: "executability", label: "실행가능성", weight: 10 },
    { key: "capital_efficiency", label: "자본효율", weight: 10 },
    { key: "risk", label: "리스크 (역지표)", weight: 10 },
  ];

  // Detect scoring convention — LLMs split between two valid readings:
  //   "weighted" → each score capped at its weight (0-20, 0-15, 0-10)
  //   "hundred"  → each score is 0-100; weights applied separately
  const useHundred = rows.some((r) => {
    const s = scorecard[r.key];
    return typeof s === "number" && s > r.weight;
  });
  const scaleMax = (r: { weight: number }) => (useHundred ? 100 : r.weight);

  return (
    <section className="overflow-hidden rounded-xl border border-ink-200 bg-white shadow-sm">
      {/* Prominent verdict banner */}
      <div
        className={`bg-gradient-to-br ${bannerGradient} px-6 py-5 text-white`}
      >
        <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-white/80">
          <BarChart className="h-3.5 w-3.5" />
          사업성 종합 판정
        </div>
        <div className="mt-2 flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="font-display text-5xl font-bold tracking-tight">
            {total}
          </span>
          <span className="text-lg text-white/70">/ 100</span>
          <span className="font-display text-2xl font-bold tracking-tight">
            · {recommendation ?? verdict}
          </span>
        </div>
        <p className="mt-2 text-sm text-white/90">{verdictExplain}</p>
        <div className="mt-4 h-1.5 w-full overflow-hidden rounded-full bg-white/20">
          <div
            className="h-full rounded-full bg-white transition-all"
            style={{ width: `${Math.min(100, total)}%` }}
          />
        </div>
      </div>

      <div className="space-y-5 p-5">
        <div className="flex items-center justify-between gap-2 text-[11px] text-ink-500">
          <span>
            80+ Strong Go · 65-79 Go · 50-64 Hold/Pivot · &lt;50 Drop
          </span>
          {useHundred && (
            <span className="text-ink-400">각 항목 0-100 / 종합=가중평균</span>
          )}
        </div>

        {/* Per-category bars */}
        <div className="space-y-2">
          {rows.map((r) => {
            const score = scorecard[r.key] ?? 0;
            const max = scaleMax(r);
            const pct = Math.min(100, (score / max) * 100);
            return (
              <div key={r.key}>
                <div className="flex items-center justify-between text-xs">
                  <span className="text-ink-700">
                    {r.label}
                    <span className="ml-1 text-[10px] text-ink-400">
                      ({r.weight}%)
                    </span>
                  </span>
                  <span className="font-mono font-semibold text-ink-800">
                    {score}
                    <span className="text-ink-400"> / {max}</span>
                  </span>
                </div>
                <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-ink-100">
                  <div
                    className="h-1.5 rounded-full bg-gradient-to-r from-brand-500 to-brand-700 transition-all"
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        {/* Unit Economics */}
        <div className="border-t border-ink-100 pt-4">
          <div className="sf-section-title mb-2">Unit Economics</div>
          <div className="grid grid-cols-3 gap-3 text-xs">
            {[
              { k: "ARPU/월", v: unitEconomics.arpu_monthly_krw, suffix: "원" },
              { k: "CAC", v: unitEconomics.cac_krw, suffix: "원" },
              { k: "LTV", v: unitEconomics.ltv_krw, suffix: "원" },
              { k: "LTV/CAC", v: unitEconomics.ltv_cac_ratio, suffix: "" },
              {
                k: "Payback",
                v: unitEconomics.payback_months,
                suffix: "개월",
              },
              {
                k: "Gross Margin",
                v: unitEconomics.gross_margin_pct,
                suffix: "%",
              },
            ].map((x) => (
              <div
                key={x.k}
                className="rounded-md border border-ink-100 bg-ink-50 px-2.5 py-2"
              >
                <div className="text-[10px] uppercase tracking-wide text-ink-500">
                  {x.k}
                </div>
                <div className="font-mono text-sm font-semibold text-ink-900">
                  {x.v === undefined
                    ? "-"
                    : `${Number(x.v).toLocaleString()}${x.suffix}`}
                </div>
              </div>
            ))}
          </div>
        </div>

        {killCriteria.length > 0 && (
          <div className="border-t border-ink-100 pt-4">
            <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-danger-700">
              <AlertTriangle className="h-3.5 w-3.5" />
              Kill Criteria
            </div>
            <ul className="space-y-1">
              {killCriteria.map((c, i) => (
                <li
                  key={i}
                  className="flex items-start gap-2 rounded-md bg-danger-50 px-2.5 py-1.5 text-xs text-danger-900"
                >
                  <span className="mt-0.5 h-1.5 w-1.5 flex-none rounded-full bg-danger-500" />
                  {c}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </section>
  );
}
