"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { api, type SessionDetail } from "@/lib/api";
import { useSessionEvents } from "@/hooks/use-sse";
import { PipelineStepper } from "@/components/pipeline-stepper";
import { RunningIndicator } from "@/components/running-indicator";
import { ValidationCard } from "@/components/validation-card";
import { OutputViewer } from "@/components/output-viewer";
import { Team3ScorecardWrapper } from "@/components/team3-scorecard-wrapper";
import { DebateViewer } from "@/components/debate-viewer";
import { ReportViewer } from "@/components/report-viewer";
import { CostDashboard } from "@/components/cost-dashboard";
import { AbortRecovery } from "@/components/abort-recovery";
import {
  ArrowLeft,
  ArrowRight,
  Radio,
  RefreshCcw,
  Trash,
} from "@/components/icons";

const STATE_LABELS: Record<string, { label: string; tone: string }> = {
  initiated: { label: "세션 생성됨", tone: "sf-pill-muted" },
  team1_intake: { label: "Team 1 실행 중", tone: "sf-pill-brand" },
  team1_awaiting_user: { label: "추가 답변 대기", tone: "sf-pill-warning" },
  team1_complete: { label: "Team 1 완료", tone: "sf-pill-success" },
  team2_analysis: { label: "Team 2 시장 분석 중", tone: "sf-pill-brand" },
  team2_validation: { label: "Team 2-2 검증 중", tone: "sf-pill-brand" },
  team2_rework: { label: "Team 2 재작업", tone: "sf-pill-warning" },
  team2_complete: { label: "Team 2 완료", tone: "sf-pill-success" },
  team3_feasibility: { label: "Team 3 사업성 검토 중", tone: "sf-pill-brand" },
  team3_validation: { label: "Team 3-2 검증 중", tone: "sf-pill-brand" },
  team3_rework: { label: "Team 3 재작업", tone: "sf-pill-warning" },
  team3_complete: { label: "Team 3 완료", tone: "sf-pill-success" },
  team4_debate: { label: "Team 4 전략 토론 중", tone: "sf-pill-brand" },
  team4_validation: { label: "Team 4-4 최종 검증 중", tone: "sf-pill-brand" },
  team4_rework: { label: "Team 4 재토론 준비", tone: "sf-pill-warning" },
  team4_complete: { label: "Team 4 완료", tone: "sf-pill-success" },
  team5_reporting: { label: "Team 5 보고서 작성 중", tone: "sf-pill-brand" },
  completed: { label: "완료", tone: "sf-pill-success" },
  aborted: { label: "중단됨", tone: "sf-pill-danger" },
  failed: { label: "실패", tone: "sf-pill-danger" },
};

export default function SessionDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const [detail, setDetail] = useState<SessionDetail | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [advancing, setAdvancing] = useState(false);

  const { events, connected } = useSessionEvents(params.id);

  const refresh = useCallback(async () => {
    try {
      setDetail(await api.getSession(params.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }, [params.id]);

  useEffect(() => {
    refresh();
  }, [refresh]);

  useEffect(() => {
    if (events.length === 0) return;
    const last = events[events.length - 1];
    if (
      [
        "state_changed",
        "agent_completed",
        "validation_result",
        "rework_required",
        "session_aborted",
        "session_completed",
      ].includes(last.type)
    ) {
      refresh();
    }
  }, [events, refresh]);

  async function submitAnswers() {
    if (!detail?.team1) return;
    setSubmitting(true);
    setError(null);
    try {
      const filled = Object.fromEntries(
        Object.entries(answers).filter(([, v]) => v.trim().length > 0),
      );
      if (Object.keys(filled).length === 0) {
        throw new Error("최소 1개 이상의 답변을 입력해주세요");
      }
      setDetail(await api.submitAnswers(detail.id, filled));
      setAnswers({});
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  }

  // Fallback path for the "질문 파싱 실패" card — submits an empty answer map
  // so the backend increments ``attempt`` and force-completes when
  // max_attempts is reached.
  async function submitEmptyRetry() {
    if (!detail?.team1) return;
    setSubmitting(true);
    setError(null);
    try {
      setDetail(await api.submitAnswers(detail.id, {}));
      setAnswers({});
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setSubmitting(false);
    }
  }

  async function advance() {
    if (!detail) return;
    setAdvancing(true);
    setError(null);
    try {
      setDetail(await api.advance(detail.id));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setAdvancing(false);
    }
  }

  async function deleteSession() {
    if (!detail) return;
    if (!confirm("이 세션과 모든 산출물을 영구 삭제합니다. 계속하시겠어요?"))
      return;
    try {
      await api.deleteSession(detail.id);
      router.push("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  async function rewindTo(
    target:
      | "team1_complete"
      | "team2_complete"
      | "team3_complete"
      | "team4_complete",
    label: string,
  ) {
    if (!detail) return;
    const inProgress = [
      "team1_intake",
      "team2_analysis",
      "team2_validation",
      "team2_rework",
      "team3_feasibility",
      "team3_validation",
      "team3_rework",
      "team4_debate",
      "team4_validation",
      "team4_rework",
      "team5_reporting",
    ].includes(detail.state);
    const warn = inProgress
      ? "⚠ 현재 실행 중인 단계를 중단하고 되돌립니다.\n"
      : "";
    if (
      !confirm(
        warn +
          `${label} 완료 지점으로 되돌립니다.\n` +
          "이후 단계 결과는 남지만, 다시 실행하려면 '진행' 버튼을 누르세요.\n" +
          "(수정 없이 바로 다시 진행하면 같은 결과가 나옵니다.)\n\n계속하시겠어요?",
      )
    ) {
      return;
    }
    setError(null);
    try {
      setDetail(await api.rewind(detail.id, target));
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    }
  }

  if (!detail) {
    return (
      <div className="mx-auto max-w-4xl px-6 py-10">
        {error ? (
          <div className="sf-card border-danger-200 text-sm text-danger-700">
            {error}
          </div>
        ) : (
          <div className="space-y-4">
            <div className="sf-skeleton h-16" />
            <div className="sf-skeleton h-40" />
            <div className="sf-skeleton h-60" />
          </div>
        )}
      </div>
    );
  }

  const ideaSpec = detail.team1?.idea_spec;
  const partial = detail.team1?.partial_spec;
  const questions = detail.team1?.questions ?? [];
  const canAdvanceToTeam2 = detail.state === "team1_complete";
  const canAdvanceToTeam3 = detail.state === "team2_complete";
  const canAdvanceToTeam4 = detail.state === "team3_complete";
  const canAdvanceToTeam5 = detail.state === "team4_complete";
  const inTeam2 = [
    "team2_analysis",
    "team2_validation",
    "team2_rework",
    "team2_complete",
    "team3_feasibility",
    "team3_validation",
    "team3_rework",
    "team3_complete",
    "team4_debate",
    "team4_validation",
    "team4_rework",
    "team4_complete",
    "team5_reporting",
    "completed",
  ].includes(detail.state);
  const inTeam3 = [
    "team3_feasibility",
    "team3_validation",
    "team3_rework",
    "team3_complete",
    "team4_debate",
    "team4_validation",
    "team4_rework",
    "team4_complete",
    "team5_reporting",
    "completed",
  ].includes(detail.state);
  const inTeam4 = [
    "team4_debate",
    "team4_validation",
    "team4_rework",
    "team4_complete",
    "team5_reporting",
    "completed",
  ].includes(detail.state);
  const isCompleted = detail.state === "completed";
  const isReporting = detail.state === "team5_reporting";

  const team3Output = [...detail.outputs]
    .reverse()
    .find((o) => o.agent_name === "Team3_Feasibility");
  const xlsxHref =
    detail.state === "team3_complete" ||
    inTeam4 ||
    isReporting ||
    isCompleted
      ? `${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/sessions/${detail.id}/financial.xlsx`
      : null;

  const stateTone = STATE_LABELS[detail.state]?.tone ?? "sf-pill-muted";
  const stateLabel = STATE_LABELS[detail.state]?.label ?? detail.state;

  return (
    <div className="mx-auto max-w-7xl px-6 py-8">
      {/* Page header */}
      <div className="mb-6 flex flex-col gap-4">
        <div>
          <Link href="/" className="sf-btn-ghost">
            <ArrowLeft className="h-4 w-4" />
            대시보드
          </Link>
        </div>
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="flex items-center gap-2">
              <span className={stateTone}>
                <span
                  className={`h-1.5 w-1.5 rounded-full ${
                    detail.state === "aborted" || detail.state === "failed"
                      ? "bg-danger-500"
                      : isCompleted
                        ? "bg-success-500"
                        : "animate-pulse bg-brand-600"
                  }`}
                />
                {stateLabel}
              </span>
              <span
                className={`sf-pill ${
                  connected
                    ? "border-success-200 bg-success-50 text-success-700"
                    : "border-ink-200 bg-ink-50 text-ink-500"
                }`}
              >
                <Radio className="h-3 w-3" />
                SSE {connected ? "live" : "—"}
              </span>
            </div>
            <h1 className="mt-2 font-display text-2xl font-bold text-ink-900">
              세션 상세
            </h1>
            <p className="mt-0.5 font-mono text-xs text-ink-500">{detail.id}</p>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={refresh}
              className="sf-btn-ghost"
              title="새로고침"
            >
              <RefreshCcw className="h-4 w-4" />
              새로고침
            </button>
            <button
              type="button"
              onClick={deleteSession}
              className="sf-btn-danger"
            >
              <Trash className="h-4 w-4" />
              세션 삭제
            </button>
          </div>
        </div>
      </div>

      {/* Stepper (full width) */}
      <div className="mb-6 space-y-4">
        <PipelineStepper
          state={detail.state}
          events={events}
          onRewind={rewindTo}
        />
        <RunningIndicator state={detail.state} events={events} />
      </div>

      {/* Main grid: left sidebar + right content */}
      <div className="grid gap-6 lg:grid-cols-[320px_1fr]">
        <aside className="space-y-4">
          <CostDashboard sessionId={detail.id} refreshKey={events.length} />

          <div className="sf-card">
            <h3 className="sf-section-title mb-2">세션 메타</h3>
            <dl className="space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-ink-500">Locale</dt>
                <dd className="font-mono text-ink-800">{detail.locale}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-ink-500">이벤트 수</dt>
                <dd className="font-mono text-ink-800">{events.length}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-ink-500">생성</dt>
                <dd className="font-mono text-ink-800">
                  {new Date(detail.created_at).toLocaleString("ko-KR", {
                    dateStyle: "short",
                    timeStyle: "short",
                  })}
                </dd>
              </div>
            </dl>
          </div>

          {detail.outputs.length > 0 && (
            <div className="sf-card">
              <h3 className="sf-section-title mb-3">
                산출물 ({detail.outputs.length})
              </h3>
              <div className="space-y-1.5">
                {detail.outputs.map((o) => (
                  <OutputViewer
                    key={o.id}
                    sessionId={detail.id}
                    output={o}
                  />
                ))}
              </div>
            </div>
          )}
        </aside>

        <div className="space-y-5">
          {error && (
            <div className="rounded-lg border border-danger-200 bg-danger-50 p-3 text-sm text-danger-700">
              {error}
            </div>
          )}

          {(detail.state === "aborted" || detail.state === "failed") && (
            <AbortRecovery detail={detail} onRecovered={setDetail} />
          )}

          {detail.state === "team1_awaiting_user" && questions.length === 0 && (
            <section className="overflow-hidden rounded-xl border border-danger-300 bg-white shadow-sm">
              <div className="border-b border-danger-200 bg-danger-50 px-5 py-3">
                <h2 className="font-display text-base font-semibold text-danger-900">
                  Team 1 응답 파싱 실패
                </h2>
                <p className="mt-0.5 text-xs text-danger-700">
                  LLM이 질문을 반환하지 않았습니다 (응답 잘림 가능성).
                  빈 답변으로 제출하면 최종 attempt가 강제 완료됩니다.
                </p>
              </div>
              <div className="p-5">
                <button
                  type="button"
                  onClick={submitEmptyRetry}
                  disabled={submitting}
                  className="sf-btn-primary"
                >
                  {submitting ? "처리 중..." : "빈 답변 제출 (재시도)"}
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </section>
          )}
          {detail.state === "team1_awaiting_user" && questions.length > 0 && (
            <section className="overflow-hidden rounded-xl border border-warning-300 bg-white shadow-sm">
              <div className="border-b border-warning-200 bg-warning-50 px-5 py-3">
                <h2 className="font-display text-base font-semibold text-warning-900">
                  Team 1이 추가 정보를 요청했습니다
                </h2>
                <p className="mt-0.5 text-xs text-warning-700">
                  {questions.length}개 질문 · 답할 수 있는 항목만 입력해도 됩니다.
                </p>
              </div>
              <div className="space-y-4 p-5">
                {questions.map((q, idx) => (
                  <div key={idx}>
                    <label className="sf-label flex items-center gap-2">
                      <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-warning-500 text-[10px] font-bold text-white">
                        {idx + 1}
                      </span>
                      {q}
                    </label>
                    <textarea
                      rows={2}
                      value={answers[`q${idx + 1}`] ?? ""}
                      onChange={(e) =>
                        setAnswers((prev) => ({
                          ...prev,
                          [`q${idx + 1}`]: e.target.value,
                        }))
                      }
                      className="sf-input resize-y"
                    />
                  </div>
                ))}
                <button
                  type="button"
                  onClick={submitAnswers}
                  disabled={submitting}
                  className="sf-btn-primary"
                >
                  {submitting ? "제출 중..." : "답변 제출"}
                  <ArrowRight className="h-4 w-4" />
                </button>
              </div>
            </section>
          )}

          {ideaSpec && (
            <section className="sf-card">
              <div className="mb-4 flex items-center justify-between border-b border-ink-100 pb-3">
                <h2 className="font-display text-base font-semibold text-ink-900">
                  아이디어 명세
                </h2>
                <span className="sf-pill-success">✓ Team 1 완료</span>
              </div>
              <dl className="grid gap-3 sm:grid-cols-2">
                {Object.entries(ideaSpec).map(([k, v]) => (
                  <div
                    key={k}
                    className="rounded-lg border border-ink-100 bg-ink-50 p-3"
                  >
                    <dt className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-brand-700">
                      {k}
                    </dt>
                    <dd className="whitespace-pre-wrap text-xs leading-relaxed text-ink-800">
                      {v}
                    </dd>
                  </div>
                ))}
              </dl>
              {canAdvanceToTeam2 && (
                <button
                  type="button"
                  onClick={advance}
                  disabled={advancing}
                  className="sf-btn-primary mt-4 w-full"
                >
                  {advancing ? "시작 중..." : "Team 2 시장 분석 시작"}
                  <ArrowRight className="h-4 w-4" />
                </button>
              )}
            </section>
          )}

          {partial && !ideaSpec && Object.keys(partial).length > 0 && (
            <section className="sf-card">
              <h2 className="sf-section-title mb-3">
                현재까지 파악된 내용 (partial_spec)
              </h2>
              <dl className="space-y-2 text-sm">
                {Object.entries(partial).map(([k, v]) => (
                  <div
                    key={k}
                    className="border-b border-ink-100 pb-2 last:border-0"
                  >
                    <dt className="text-[10px] font-semibold uppercase tracking-wider text-ink-500">
                      {k}
                    </dt>
                    <dd className="mt-0.5 whitespace-pre-wrap text-ink-800">
                      {v}
                    </dd>
                  </div>
                ))}
              </dl>
            </section>
          )}

          {inTeam2 && detail.validations.length > 0 && (
            <section className="space-y-3">
              <h2 className="sf-section-title">검증 이력</h2>
              <div className="space-y-3">
                {detail.validations.map((v) => (
                  <ValidationCard key={v.id} v={v} />
                ))}
              </div>
            </section>
          )}

          {canAdvanceToTeam3 && (
            <section className="sf-card border-brand-200 bg-brand-50">
              <p className="mb-3 text-sm text-brand-900">
                Team 2 시장 분석이 완료되었습니다. 다음 단계는 사업성 검토입니다.
              </p>
              <button
                type="button"
                onClick={advance}
                disabled={advancing}
                className="sf-btn-primary w-full"
              >
                {advancing ? "시작 중..." : "Team 3 사업성 검토 시작"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </section>
          )}

          {inTeam3 && team3Output && (
            <Team3ScorecardWrapper
              sessionId={detail.id}
              outputId={team3Output.id}
              xlsxHref={xlsxHref}
            />
          )}

          {canAdvanceToTeam4 && (
            <section className="sf-card border-brand-200 bg-brand-50">
              <p className="mb-3 text-sm text-brand-900">
                사업성 검토가 완료되었습니다. 3팀(정공법·파괴적 혁신·플랫폼)이 5라운드 토론을 진행합니다.
              </p>
              <button
                type="button"
                onClick={advance}
                disabled={advancing}
                className="sf-btn-primary w-full"
              >
                {advancing ? "시작 중..." : "Team 4 전략 토론 시작"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </section>
          )}

          {inTeam4 && detail.debate_rounds.length > 0 && (
            <DebateViewer rounds={detail.debate_rounds} />
          )}

          {canAdvanceToTeam5 && (
            <section className="sf-card border-brand-200 bg-brand-50">
              <p className="mb-3 text-sm text-brand-900">
                전략 토론이 완료되었습니다. 이제 Team 5가 Team 1~4 결과를 통합한
                <strong> 최종 사업 실행 보고서 (Part 0~9)</strong>를 작성합니다.
              </p>
              <button
                type="button"
                onClick={advance}
                disabled={advancing}
                className="sf-btn-primary w-full"
              >
                {advancing ? "시작 중..." : "Team 5 최종 보고서 작성 시작"}
                <ArrowRight className="h-4 w-4" />
              </button>
            </section>
          )}

          {isReporting && (
            <section className="sf-card border-brand-200 bg-brand-50">
              <p className="flex items-center gap-2 text-sm text-brand-900">
                <span className="h-2 w-2 animate-pulse rounded-full bg-brand-600" />
                Team 5가 최종 보고서를 작성 중입니다...
              </p>
            </section>
          )}

          {isCompleted && <ReportViewer sessionId={detail.id} />}

          <section className="sf-card">
            <h3 className="sf-section-title mb-3">
              실시간 이벤트 로그 ({events.length})
            </h3>
            <div className="max-h-60 overflow-auto rounded-md border border-ink-100 bg-ink-50">
              <table className="w-full text-left text-[10px]">
                <thead className="sticky top-0 bg-ink-100 text-ink-500">
                  <tr>
                    <th className="px-2 py-1 font-semibold">#</th>
                    <th className="px-2 py-1 font-semibold">Type</th>
                    <th className="px-2 py-1 font-semibold">Payload</th>
                  </tr>
                </thead>
                <tbody>
                  {events.map((e) => (
                    <tr key={e.id} className="border-t border-ink-100">
                      <td className="px-2 py-1 font-mono text-ink-500">
                        {e.id}
                      </td>
                      <td className="px-2 py-1 font-mono font-semibold text-brand-700">
                        {e.type}
                      </td>
                      <td className="px-2 py-1 font-mono text-ink-600">
                        {JSON.stringify(e.payload).slice(0, 120)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
}
