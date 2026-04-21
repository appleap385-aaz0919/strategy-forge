"use client";

import { useState } from "react";
import { Sparkles, Zap } from "@/components/icons";

type HelloResponse = {
  agent: string;
  content: string;
  model: string;
  cost_usd: number;
  input_tokens: number;
  output_tokens: number;
  duration_sec: number;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export function HelloAgent() {
  const [message, setMessage] = useState("안녕 StrategyForge");
  const [locale, setLocale] = useState<"ko" | "en">("ko");
  const [data, setData] = useState<HelloResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function run() {
    setLoading(true);
    setError(null);
    setData(null);
    try {
      const res = await fetch(`${API_BASE}/hello`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message, locale }),
      });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      setData((await res.json()) as HelloResponse);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-col gap-2 sm:flex-row">
        <input
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          placeholder="메시지"
          className="sf-input flex-1"
        />
        <select
          value={locale}
          onChange={(e) => setLocale(e.target.value as "ko" | "en")}
          className="sf-input w-auto sm:w-24"
        >
          <option value="ko">한국어</option>
          <option value="en">English</option>
        </select>
        <button
          type="button"
          onClick={run}
          disabled={loading || !message.trim()}
          className="sf-btn-primary"
        >
          <Sparkles className={`h-4 w-4 ${loading ? "animate-pulse" : ""}`} />
          {loading ? "실행 중..." : "실행"}
        </button>
      </div>

      {error && (
        <div className="rounded-lg border border-danger-200 bg-danger-50 p-2.5 text-xs text-danger-700">
          {error}
        </div>
      )}

      {data && (
        <div className="space-y-2 rounded-lg border border-ink-200 bg-ink-50 p-4 animate-slide-up">
          <div className="whitespace-pre-wrap text-sm text-ink-800">
            {data.content}
          </div>
          <div className="border-t border-ink-200 pt-2">
            <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-[11px] text-ink-500 sm:grid-cols-4">
              <div>
                <dt>Model</dt>
                <dd className="font-mono text-ink-800">{data.model}</dd>
              </div>
              <div>
                <dt>Tokens</dt>
                <dd className="font-mono text-ink-800">
                  {data.input_tokens}/{data.output_tokens}
                </dd>
              </div>
              <div>
                <dt>Cost</dt>
                <dd className="font-mono text-ink-800">
                  ${data.cost_usd.toFixed(6)}
                </dd>
              </div>
              <div>
                <dt>Duration</dt>
                <dd className="font-mono text-ink-800">{data.duration_sec}s</dd>
              </div>
            </dl>
          </div>
        </div>
      )}
    </div>
  );
}
