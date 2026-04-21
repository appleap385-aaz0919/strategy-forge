const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

async function request<T>(
  path: string,
  init?: RequestInit,
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    credentials: "include",
    cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  return (await res.json()) as T;
}

// ---------------- types ----------------

export type IdeaInput = {
  one_liner?: string;
  problem?: string;
  solution?: string;
  target?: string;
  competition?: string;
  revenue_model?: string;
  capability?: string;
  stage?: string;
  goals?: string;
  constraints?: string;
  free_form?: string;
};

export type SessionCreateResponse = {
  session_id: string;
  anon_user_id: string;
  locale: "ko" | "en";
  state: string;
};

export type Team1Status = {
  status: "complete" | "need_more_info";
  attempt: number;
  questions: string[];
  missing_items: string[];
  idea_spec: Record<string, string> | null;
  partial_spec: Record<string, string> | null;
};

export type AgentOutputSummary = {
  id: string;
  agent_name: string;
  attempt: number;
  model: string;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  duration_sec: number;
  created_at: string;
};

export type AgentOutputDetail = AgentOutputSummary & {
  content_md: string | null;
  structured: Record<string, unknown>;
  references: Array<Record<string, unknown>>;
};

export type ValidationSummary = {
  id: string;
  target_agent: string;
  target_attempt: number;
  validator_name: string;
  total_score: number;
  passed: boolean;
  section_scores: Record<string, number>;
  critical_issues: Array<{ section?: string; issue?: string }>;
  minor_issues: Array<{ section?: string; issue?: string }>;
  must_fix_top3: string[];
  rework_guide: string | null;
  created_at: string;
};

export type SessionDetail = {
  id: string;
  anon_user_id: string;
  locale: "ko" | "en";
  state: string;
  created_at: string;
  updated_at: string;
  total_input_tokens: number;
  total_output_tokens: number;
  total_cost_usd: number;
  team1: Team1Status | null;
  outputs: AgentOutputSummary[];
  validations: ValidationSummary[];
  debate_rounds: DebateRoundSummary[];
};

export type AgentCostBreakdown = {
  agent_name: string;
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
};

export type CostSummary = {
  total_cost_usd: number;
  limit_usd: number;
  usage_pct: number;
  total_input_tokens: number;
  total_output_tokens: number;
  by_agent: AgentCostBreakdown[];
};

export type DebateRoundSummary = {
  id: string;
  debate_attempt: number;
  round_num: number;
  team_scores: Record<string, number>;
  strategies: Record<
    string,
    { summary?: string; output_id?: string; structured?: Record<string, unknown> }
  >;
  log_md: string | null;
  created_at: string;
};

// ---------------- endpoints ----------------

export const api = {
  createSession: (locale: "ko" | "en") =>
    request<SessionCreateResponse>("/sessions", {
      method: "POST",
      body: JSON.stringify({ locale }),
    }),

  getSession: (id: string) =>
    request<SessionDetail>(`/sessions/${id}`),

  submitIdea: (id: string, idea: IdeaInput) =>
    request<SessionDetail>(`/sessions/${id}/idea`, {
      method: "POST",
      body: JSON.stringify({ idea }),
    }),

  submitAnswers: (id: string, answers: Record<string, string>) =>
    request<SessionDetail>(`/sessions/${id}/answers`, {
      method: "POST",
      body: JSON.stringify({ answers }),
    }),

  advance: (id: string) =>
    request<SessionDetail>(`/sessions/${id}/advance`, { method: "POST" }),

  deleteSession: async (id: string): Promise<void> => {
    const res = await fetch(`${API_BASE}/sessions/${id}`, {
      method: "DELETE",
      credentials: "include",
    });
    if (!res.ok && res.status !== 204) {
      throw new Error(`${res.status} ${res.statusText}`);
    }
  },

  getCost: (id: string) => request<CostSummary>(`/sessions/${id}/cost`),

  recover: (
    id: string,
    action: "manual_approve" | "restart" | "redesign",
  ) =>
    request<SessionDetail>(`/sessions/${id}/recover`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),

  rewind: (
    id: string,
    target:
      | "team1_complete"
      | "team2_complete"
      | "team3_complete"
      | "team4_complete",
  ) =>
    request<SessionDetail>(`/sessions/${id}/rewind`, {
      method: "POST",
      body: JSON.stringify({ target }),
    }),

  getOutput: (sessionId: string, outputId: string) =>
    request<AgentOutputDetail>(`/sessions/${sessionId}/outputs/${outputId}`),

  getReportMarkdown: async (sessionId: string): Promise<string> => {
    const res = await fetch(`${API_BASE}/sessions/${sessionId}/report.md`, {
      credentials: "include",
      cache: "no-store",
    });
    if (!res.ok) throw new Error(`${res.status} ${res.statusText}`);
    return res.text();
  },
};

export const reportUrls = (sessionId: string) => ({
  md: `${API_BASE}/sessions/${sessionId}/report.md`,
  docx: `${API_BASE}/sessions/${sessionId}/report.docx`,
  pdf: `${API_BASE}/sessions/${sessionId}/report.pdf`,
  xlsx: `${API_BASE}/sessions/${sessionId}/financial.xlsx`,
});
