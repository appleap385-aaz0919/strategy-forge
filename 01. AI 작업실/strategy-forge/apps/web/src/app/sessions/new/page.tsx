"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { ArrowLeft, ArrowRight, Sparkles } from "@/components/icons";
import { api, type IdeaInput } from "@/lib/api";

type Mode = "guided" | "free";

const FIELDS: {
  key: keyof IdeaInput;
  label: string;
  placeholder: string;
  rows?: number;
}[] = [
  {
    key: "one_liner",
    label: "한 줄 요약",
    placeholder: "예: 교사용 AI 문항 자동 생성·채점 SaaS",
    rows: 1,
  },
  {
    key: "problem",
    label: "문제 인식",
    placeholder: "현재 어떤 불편 · 페인포인트가 있나요?",
    rows: 3,
  },
  {
    key: "solution",
    label: "솔루션",
    placeholder: "어떤 방식으로 해결하나요?",
    rows: 3,
  },
  {
    key: "target",
    label: "타겟 고객",
    placeholder: "주 사용자 · 세그먼트 · 지불 의사",
    rows: 2,
  },
  {
    key: "competition",
    label: "경쟁 · 차별화",
    placeholder: "유사 서비스와의 차이점",
    rows: 2,
  },
  {
    key: "revenue_model",
    label: "수익 모델",
    placeholder: "어떻게 돈을 버나요? (구독 · 라이선스 · 커미션 등)",
    rows: 2,
  },
  {
    key: "capability",
    label: "창업자 역량 · 리소스",
    placeholder: "팀 구성 · 자금 · 보유 기술",
    rows: 2,
  },
  {
    key: "stage",
    label: "현재 진척도",
    placeholder: "아이디어 / 프로토타입 / MVP / 출시",
    rows: 1,
  },
  {
    key: "goals",
    label: "1년 / 3년 목표",
    placeholder: "달성하고 싶은 정량 성과",
    rows: 2,
  },
  {
    key: "constraints",
    label: "제약사항",
    placeholder: "예산 · 시간 · 지역 · 규제 등",
    rows: 2,
  },
];

export default function NewSessionPage() {
  const router = useRouter();
  const [mode, setMode] = useState<Mode>("guided");
  const [locale, setLocale] = useState<"ko" | "en">("ko");
  const [values, setValues] = useState<IdeaInput>({});
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function set<K extends keyof IdeaInput>(key: K, v: string) {
    setValues((prev) => ({ ...prev, [key]: v }));
  }

  async function submit() {
    setError(null);
    setSubmitting(true);
    try {
      const session = await api.createSession(locale);
      const idea: IdeaInput =
        mode === "free" ? { free_form: values.free_form } : values;
      await api.submitIdea(session.session_id, idea);
      router.push(`/sessions/${session.session_id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setSubmitting(false);
    }
  }

  const hasInput =
    mode === "free"
      ? (values.free_form ?? "").trim().length > 10
      : (values.one_liner ?? "").trim().length > 0;

  const filledCount = FIELDS.filter(
    (f) => (values[f.key] as string | undefined)?.trim().length,
  ).length;

  return (
    <div className="mx-auto max-w-3xl px-6 py-10">
      {/* Header */}
      <div className="mb-6 flex items-center gap-3">
        <button
          type="button"
          onClick={() => router.back()}
          className="sf-btn-ghost"
        >
          <ArrowLeft className="h-4 w-4" />
          뒤로
        </button>
      </div>

      <header className="mb-8">
        <div className="mb-2 flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-brand-700" />
          <span className="sf-section-title">New Session</span>
        </div>
        <h1 className="font-display text-3xl font-bold text-ink-900">
          사업 아이디어 입력
        </h1>
        <p className="mt-2 text-sm text-ink-600">
          Team 1이 입력 내용을 검토하여 누락된 정보가 있으면 추가 질문을 드립니다.
          불완전해도 괜찮습니다 — 최대 3회 질문 루프가 자동 실행됩니다.
        </p>
      </header>

      {/* Settings: locale + mode */}
      <section className="sf-card mb-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <label className="sf-label mb-1">응답 언어</label>
            <div className="inline-flex rounded-lg border border-ink-200 p-0.5">
              {(["ko", "en"] as const).map((l) => (
                <button
                  key={l}
                  type="button"
                  onClick={() => setLocale(l)}
                  className={`cursor-pointer rounded-md px-3 py-1 text-xs font-medium transition ${
                    locale === l
                      ? "bg-brand-700 text-white shadow-sm"
                      : "text-ink-600 hover:bg-ink-50"
                  }`}
                >
                  {l === "ko" ? "한국어" : "English"}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="sf-label mb-1">입력 방식</label>
            <div className="inline-flex rounded-lg border border-ink-200 p-0.5">
              {(
                [
                  { k: "guided", label: "항목별 입력" },
                  { k: "free", label: "자유 서술" },
                ] as const
              ).map((m) => (
                <button
                  key={m.k}
                  type="button"
                  onClick={() => setMode(m.k)}
                  className={`cursor-pointer rounded-md px-3 py-1 text-xs font-medium transition ${
                    mode === m.k
                      ? "bg-brand-700 text-white shadow-sm"
                      : "text-ink-600 hover:bg-ink-50"
                  }`}
                >
                  {m.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* Form */}
      {mode === "guided" ? (
        <section className="sf-card mb-6">
          <div className="mb-4 flex items-center justify-between border-b border-ink-100 pb-3">
            <div>
              <h2 className="font-display text-base font-semibold text-ink-900">
                항목별 입력
              </h2>
              <p className="text-xs text-ink-500">
                한 줄 요약만 있어도 제출 가능. Team 1이 나머지를 물어봅니다.
              </p>
            </div>
            <span className="sf-pill-muted font-mono">
              {filledCount} / {FIELDS.length}
            </span>
          </div>

          <div className="space-y-4">
            {FIELDS.map((f, idx) => (
              <div key={f.key}>
                <div className="mb-1.5 flex items-center justify-between">
                  <label className="text-sm font-medium text-ink-800">
                    <span className="mr-2 inline-flex h-5 w-5 items-center justify-center rounded-full bg-brand-50 text-[10px] font-bold text-brand-700">
                      {idx + 1}
                    </span>
                    {f.label}
                  </label>
                  {idx === 0 && (
                    <span className="text-[10px] font-medium uppercase tracking-wider text-brand-700">
                      Required
                    </span>
                  )}
                </div>
                <textarea
                  value={(values[f.key] as string | undefined) ?? ""}
                  onChange={(e) => set(f.key, e.target.value)}
                  placeholder={f.placeholder}
                  rows={f.rows ?? 2}
                  className="sf-input resize-y"
                />
              </div>
            ))}
          </div>
        </section>
      ) : (
        <section className="sf-card mb-6">
          <label className="sf-label">아이디어 자유 서술</label>
          <p className="sf-hint mb-2">
            사업 아이디어를 자유롭게 작성. Team 1이 구조화하고 부족한 부분을 질문합니다.
          </p>
          <textarea
            value={values.free_form ?? ""}
            onChange={(e) => set("free_form", e.target.value)}
            placeholder="예: 교사들이 교과서 단원별로 AI 문항을 자동 생성하고 시험지 조립 · 배포 · 자동채점까지 한 번에 가능한 SaaS. 타겟은 초중고 수학 교사이며..."
            rows={14}
            className="sf-input resize-y"
          />
          <div className="mt-2 text-right text-xs text-ink-500">
            {(values.free_form ?? "").length} 자
          </div>
        </section>
      )}

      {error && (
        <div className="mb-4 rounded-lg border border-danger-200 bg-danger-50 p-3 text-sm text-danger-700">
          {error}
        </div>
      )}

      {/* Footer actions */}
      <footer className="sticky bottom-4 z-10 rounded-xl border border-ink-200 bg-white/90 p-4 shadow-md backdrop-blur-md">
        <div className="flex items-center justify-between gap-4">
          <div className="text-xs text-ink-500">
            제출 후 Team 1이 <span className="font-semibold text-ink-700">10~30초</span> 내 응답합니다 (Bridge 모드 기준).
          </div>
          <button
            type="button"
            onClick={submit}
            disabled={submitting || !hasInput}
            className="sf-btn-primary"
          >
            {submitting ? "제출 중..." : "Team 1 실행"}
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </footer>
    </div>
  );
}
