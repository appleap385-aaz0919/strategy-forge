"use client";

import { useState } from "react";
import { Check, Radio, X } from "@/components/icons";

type HealthResponse = {
  status: string;
  app: string;
  version: string;
  env: string;
  llm_backend_resolved: "mock" | "api" | "bridge";
  llm_backend_env: string | null;
  llm_mock_env: boolean;
  anthropic_api_key_set: boolean;
  claude_bridge_url: string;
  database: string;
  event_bus: string;
  storage_backend: string;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

const BACKEND_LABEL: Record<string, { label: string; tone: string }> = {
  mock: { label: "Mock · Fixtures", tone: "sf-pill-muted" },
  api: { label: "API · Anthropic Key", tone: "sf-pill-brand" },
  bridge: { label: "Bridge · OAuth", tone: "sf-pill-success" },
};

export function HealthPing() {
  const [data, setData] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function ping() {
    setLoading(true);
    setError(null);
    setData(null);
    try {
      const res = await fetch(`${API_BASE}/health`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setData((await res.json()) as HealthResponse);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3">
      <button
        type="button"
        onClick={ping}
        disabled={loading}
        className="sf-btn-secondary w-full"
      >
        <Radio className={`h-4 w-4 ${loading ? "animate-pulse" : ""}`} />
        {loading ? "확인 중..." : "헬스 체크 실행"}
      </button>

      {error && (
        <div className="flex items-start gap-2 rounded-lg border border-danger-200 bg-danger-50 p-3 text-sm text-danger-700">
          <X className="mt-0.5 h-4 w-4 flex-none" />
          <div>
            <div className="font-semibold">연결 실패</div>
            <div className="mt-0.5 text-xs">{error}</div>
            <div className="mt-1 text-xs text-danger-600">
              API 서버가 실행 중인지 확인하세요 ({API_BASE}).
            </div>
          </div>
        </div>
      )}

      {data && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-success-700">
            <Check className="h-4 w-4" />
            {data.app} v{data.version}
          </div>

          <div className="flex flex-wrap gap-1.5">
            <span className={BACKEND_LABEL[data.llm_backend_resolved]?.tone ?? "sf-pill-muted"}>
              {BACKEND_LABEL[data.llm_backend_resolved]?.label ?? data.llm_backend_resolved}
            </span>
            <span className="sf-pill-muted">env · {data.env}</span>
            <span className="sf-pill-muted">db · {data.database}</span>
            <span className="sf-pill-muted">bus · {data.event_bus}</span>
            <span className="sf-pill-muted">storage · {data.storage_backend}</span>
          </div>

          <dl className="grid grid-cols-2 gap-x-4 gap-y-1.5 border-t border-ink-100 pt-3 text-xs">
            <div>
              <dt className="text-ink-500">LLM Mock (env)</dt>
              <dd className="font-mono text-ink-800">{String(data.llm_mock_env)}</dd>
            </div>
            <div>
              <dt className="text-ink-500">LLM Backend (env)</dt>
              <dd className="font-mono text-ink-800">
                {data.llm_backend_env ?? "(unset)"}
              </dd>
            </div>
            <div>
              <dt className="text-ink-500">API Key set</dt>
              <dd className="font-mono text-ink-800">
                {String(data.anthropic_api_key_set)}
              </dd>
            </div>
            <div>
              <dt className="text-ink-500">Bridge URL</dt>
              <dd className="font-mono text-[11px] text-ink-800">
                {data.claude_bridge_url}
              </dd>
            </div>
          </dl>
        </div>
      )}
    </div>
  );
}
