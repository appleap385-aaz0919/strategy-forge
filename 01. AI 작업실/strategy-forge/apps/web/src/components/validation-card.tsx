"use client";

import { AlertTriangle, Check, X } from "@/components/icons";
import type { ValidationSummary } from "@/lib/api";

export function ValidationCard({ v }: { v: ValidationSummary }) {
  const passed = v.passed;
  const border = passed ? "border-success-300" : "border-danger-300";
  const headerBg = passed ? "bg-success-50" : "bg-danger-50";
  const scoreColor = passed ? "text-success-700" : "text-danger-700";
  const iconBg = passed
    ? "bg-success-500 text-white"
    : "bg-danger-500 text-white";

  return (
    <div className={`overflow-hidden rounded-xl border ${border} bg-white shadow-sm`}>
      {/* Header */}
      <div className={`${headerBg} border-b ${border} px-4 py-3`}>
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-3">
            <span
              className={`flex h-9 w-9 flex-none items-center justify-center rounded-lg ${iconBg}`}
            >
              {passed ? (
                <Check className="h-5 w-5" />
              ) : (
                <X className="h-5 w-5" />
              )}
            </span>
            <div>
              <div className="flex items-center gap-2">
                <span className="sf-section-title">
                  {v.target_agent} · attempt {v.target_attempt}
                </span>
              </div>
              <h3 className={`font-display text-base font-bold ${scoreColor}`}>
                {passed ? "PASSED" : "REJECTED"}
              </h3>
            </div>
          </div>
          <div className="text-right">
            <div className={`font-display text-2xl font-bold ${scoreColor}`}>
              {v.total_score}
              <span className="text-sm font-medium text-ink-400">/100</span>
            </div>
            <div className="text-[10px] uppercase tracking-wider text-ink-500">
              {v.validator_name}
            </div>
          </div>
        </div>
      </div>

      {/* Section scores as mini bars */}
      {Object.keys(v.section_scores).length > 0 && (
        <div className="grid grid-cols-2 gap-x-4 gap-y-2 border-b border-ink-100 px-4 py-3 sm:grid-cols-3 lg:grid-cols-5">
          {Object.entries(v.section_scores).map(([k, score]) => {
            const pct = Math.min(100, (Number(score) / 25) * 100);
            return (
              <div key={k}>
                <div className="flex items-center justify-between text-[11px]">
                  <span className="text-ink-500">{k}</span>
                  <span className="font-mono font-semibold text-ink-800">
                    {String(score)}
                  </span>
                </div>
                <div className="mt-1 h-1 w-full rounded-full bg-ink-100">
                  <div
                    className={`h-1 rounded-full ${
                      passed ? "bg-success-500" : "bg-danger-500"
                    }`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Must-fix Top 3 */}
      {!passed && v.must_fix_top3.length > 0 && (
        <div className="border-b border-ink-100 px-4 py-3">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-danger-700">
            <AlertTriangle className="h-3.5 w-3.5" />
            Must Fix · Top {v.must_fix_top3.length}
          </div>
          <ol className="space-y-1.5">
            {v.must_fix_top3.map((m, i) => (
              <li
                key={i}
                className="flex items-start gap-2 rounded-md bg-danger-50/60 px-2.5 py-1.5 text-xs text-danger-900"
              >
                <span className="font-mono font-bold text-danger-500">
                  {i + 1}.
                </span>
                <span>{m}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      {/* Critical / Minor issues collapsible */}
      {(v.critical_issues.length > 0 || v.minor_issues.length > 0) && (
        <details className="border-b border-ink-100 px-4 py-3 group">
          <summary className="flex cursor-pointer items-center justify-between text-xs font-medium text-ink-600">
            <span>
              Critical ({v.critical_issues.length}) · Minor ({v.minor_issues.length})
            </span>
            <span className="text-ink-400 group-open:rotate-180 transition">▾</span>
          </summary>
          <div className="mt-2 space-y-2 text-xs">
            {v.critical_issues.map((i, idx) => (
              <div key={`c${idx}`} className="rounded-md border border-danger-200 bg-danger-50 px-2.5 py-1.5">
                <strong className="text-danger-700">{i.section}:</strong>{" "}
                <span className="text-ink-800">{i.issue}</span>
              </div>
            ))}
            {v.minor_issues.map((i, idx) => (
              <div key={`m${idx}`} className="rounded-md border border-ink-200 bg-ink-50 px-2.5 py-1.5">
                <strong className="text-ink-700">{i.section}:</strong>{" "}
                <span className="text-ink-600">{i.issue}</span>
              </div>
            ))}
          </div>
        </details>
      )}

      {v.rework_guide && (
        <div className="px-4 py-3 text-xs italic text-ink-600">
          {v.rework_guide}
        </div>
      )}
    </div>
  );
}
