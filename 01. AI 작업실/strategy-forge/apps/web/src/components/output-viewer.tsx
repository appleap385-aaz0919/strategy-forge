"use client";

import { useState } from "react";
import {
  api,
  type AgentOutputDetail,
  type AgentOutputSummary,
} from "@/lib/api";
import { ChevronDown, ChevronRight, FileText } from "@/components/icons";

export function OutputViewer({
  sessionId,
  output,
}: {
  sessionId: string;
  output: AgentOutputSummary;
}) {
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState<AgentOutputDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function toggle() {
    if (open) {
      setOpen(false);
      return;
    }
    if (!detail) {
      setLoading(true);
      try {
        setDetail(await api.getOutput(sessionId, output.id));
      } catch (err) {
        setError(err instanceof Error ? err.message : String(err));
      } finally {
        setLoading(false);
      }
    }
    setOpen(true);
  }

  return (
    <div className="overflow-hidden rounded-lg border border-ink-200 bg-white transition-all hover:border-ink-300">
      <button
        type="button"
        onClick={toggle}
        className="flex w-full cursor-pointer items-center gap-3 px-3 py-2 text-left text-sm hover:bg-ink-50"
      >
        {open ? (
          <ChevronDown className="h-4 w-4 flex-none text-ink-400" />
        ) : (
          <ChevronRight className="h-4 w-4 flex-none text-ink-400" />
        )}
        <FileText className="h-4 w-4 flex-none text-brand-700" />
        <span className="min-w-0 flex-1 font-mono text-xs font-medium text-ink-800">
          {output.agent_name}
          <span className="ml-1.5 text-ink-400">#{output.attempt}</span>
        </span>
        <div className="flex items-center gap-3 text-[11px] text-ink-500">
          <span className="hidden font-mono sm:inline">
            {output.input_tokens}/{output.output_tokens}
          </span>
          <span className="font-mono font-semibold text-ink-700">
            ${output.cost_usd.toFixed(4)}
          </span>
          <span className="hidden font-mono sm:inline">
            {output.duration_sec}s
          </span>
        </div>
      </button>

      {open && (
        <div className="animate-slide-up border-t border-ink-100 p-3">
          {loading && <div className="sf-skeleton h-24" />}
          {error && (
            <div className="rounded-md border border-danger-200 bg-danger-50 p-2 text-xs text-danger-700">
              {error}
            </div>
          )}
          {detail && (
            <>
              {detail.content_md && (
                <pre className="max-h-96 overflow-auto whitespace-pre-wrap rounded-md bg-ink-50 p-3 text-xs text-ink-800">
                  {detail.content_md}
                </pre>
              )}
              {Object.keys(detail.structured ?? {}).length > 0 && (
                <details className="mt-2 text-xs">
                  <summary className="cursor-pointer font-medium text-ink-600 hover:text-ink-900">
                    Structured JSON
                  </summary>
                  <pre className="mt-1 max-h-60 overflow-auto rounded-md bg-ink-50 p-2 font-mono text-[10px] text-ink-800">
                    {JSON.stringify(detail.structured, null, 2)}
                  </pre>
                </details>
              )}
              {detail.references.length > 0 && (
                <details className="mt-2 text-xs">
                  <summary className="cursor-pointer font-medium text-ink-600 hover:text-ink-900">
                    References ({detail.references.length})
                  </summary>
                  <ul className="ml-4 mt-1 list-disc space-y-0.5 text-ink-700">
                    {detail.references.map((r, i) => (
                      <li key={i}>
                        <span className="font-medium">
                          {String(r.title ?? "")}
                        </span>{" "}
                        — {String(r.publisher ?? "")} (
                        {String(r.year ?? "")}){" "}
                        <span className="sf-pill-muted font-mono text-[10px]">
                          {String(r.grade ?? "")}
                        </span>
                      </li>
                    ))}
                  </ul>
                </details>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
