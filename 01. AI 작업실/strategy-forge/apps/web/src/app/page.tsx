import Link from "next/link";
import { HealthPing } from "@/components/health-ping";
import { HelloAgent } from "@/components/hello-agent";
import {
  ArrowRight,
  BarChart,
  Clock,
  FileText,
  Sparkles,
  Trophy,
  Users,
} from "@/components/icons";

const PIPELINE = [
  { no: 1, label: "요구사항 분석", desc: "아이디어 완전성 평가 + 추가 질문 루프" },
  { no: 2, label: "시장성 분석", desc: "TAM/SAM/SOM · 경쟁사 · 출처 기반" },
  { no: 3, label: "사업성 검토", desc: "Unit Economics · 3시나리오 · Go/Hold" },
  { no: 4, label: "전략 토론", desc: "3팀 × 5라운드 · 조기 종료 90점" },
  { no: 5, label: "최종 보고서", desc: "Part 0~9 통합 · MD/PDF/DOCX" },
];

const SAFEGUARDS = [
  { icon: Clock, label: "반려 3회 한도", value: "Team 2/3/4 각각" },
  { icon: Users, label: "토론 5 라운드", value: "90점 조기 종료" },
  { icon: BarChart, label: "비용 상한 $30", value: "세션당 하드캡" },
  { icon: Trophy, label: "최고점 보존", value: "실패 시 복구 옵션" },
];

export default function HomePage() {
  return (
    <div className="mx-auto max-w-7xl px-6 py-10">
      {/* Hero */}
      <section className="relative overflow-hidden rounded-2xl border border-ink-200 bg-gradient-to-br from-brand-900 via-brand-800 to-brand-950 p-10 text-white shadow-md">
        <div
          className="absolute inset-0 opacity-[0.08]"
          style={{
            backgroundImage:
              "radial-gradient(circle at 20% 30%, white 1px, transparent 1px), radial-gradient(circle at 80% 60%, white 1px, transparent 1px)",
            backgroundSize: "60px 60px, 80px 80px",
          }}
          aria-hidden="true"
        />
        <div className="relative grid gap-8 lg:grid-cols-[1.3fr_1fr] lg:items-center">
          <div>
            <span className="sf-pill border-white/20 bg-white/10 text-white/90">
              <Sparkles className="h-3.5 w-3.5" />
              Multi-agent business intelligence
            </span>
            <h1 className="mt-5 font-display text-4xl font-bold leading-tight tracking-tight sm:text-5xl">
              아이디어에서
              <br />
              <span className="bg-gradient-to-r from-accent-500 to-brand-300 bg-clip-text text-transparent">
                실행 가능한 전략까지
              </span>
            </h1>
            <p className="mt-4 max-w-xl text-base leading-relaxed text-brand-100/90">
              10개의 AI 전문가 에이전트가 순차·병렬·경쟁적으로 협업하여
              요구사항 분석 → 시장 조사 → 사업성 검토 → 전략 토론 →
              최종 보고서까지 자동 생성합니다.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link
                href="/sessions/new"
                className="group inline-flex items-center gap-2 rounded-lg bg-white px-5 py-2.5 text-sm font-semibold text-brand-900 shadow-sm transition-all hover:bg-brand-50"
              >
                <Sparkles className="h-4 w-4" />새 분석 시작
                <ArrowRight className="h-4 w-4 transition-transform group-hover:translate-x-0.5" />
              </Link>
              <a
                href="http://localhost:8000/docs"
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-2 rounded-lg border border-white/20 px-5 py-2.5 text-sm font-medium text-white/90 transition-all hover:bg-white/10"
              >
                <FileText className="h-4 w-4" />
                API 문서
              </a>
            </div>
          </div>

          {/* Pipeline preview */}
          <div className="relative">
            <div className="rounded-xl border border-white/10 bg-black/20 p-4 backdrop-blur-sm">
              <div className="mb-3 flex items-center gap-2">
                <div className="h-2 w-2 animate-pulse rounded-full bg-accent-500" />
                <span className="text-xs font-semibold uppercase tracking-wider text-brand-200">
                  Pipeline · 5 phases
                </span>
              </div>
              <ol className="space-y-2">
                {PIPELINE.map((p) => (
                  <li
                    key={p.no}
                    className="flex items-start gap-3 rounded-lg bg-white/5 p-2.5"
                  >
                    <span className="mt-0.5 flex h-6 w-6 flex-none items-center justify-center rounded-md bg-brand-700/60 text-[11px] font-bold text-brand-100">
                      {p.no}
                    </span>
                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-semibold text-white">
                        {p.label}
                      </div>
                      <div className="text-xs text-brand-200/80">{p.desc}</div>
                    </div>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </div>
      </section>

      {/* Safeguards */}
      <section className="mt-10">
        <h2 className="sf-section-title mb-3">신뢰도 게이트</h2>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {SAFEGUARDS.map((s) => (
            <div key={s.label} className="sf-card">
              <s.icon className="h-5 w-5 text-brand-700" />
              <div className="mt-3 text-sm font-semibold text-ink-900">
                {s.label}
              </div>
              <div className="mt-0.5 text-xs text-ink-500">{s.value}</div>
            </div>
          ))}
        </div>
      </section>

      {/* Diagnostics */}
      <section className="mt-10 grid gap-5 lg:grid-cols-2">
        <div className="sf-card">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-base font-semibold text-ink-900">
              API 헬스 체크
            </h2>
            <span className="sf-pill-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-success-500" />
              Port 8000
            </span>
          </div>
          <p className="mb-4 text-xs text-ink-500">
            현재 실행 중인 백엔드 모드(mock / api / bridge)와 리소스 연결 상태를 확인합니다.
          </p>
          <HealthPing />
        </div>

        <div className="sf-card">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="font-display text-base font-semibold text-ink-900">
              스모크 테스트 — Hello Agent
            </h2>
            <span className="sf-pill-muted">Phase 1</span>
          </div>
          <p className="mb-4 text-xs text-ink-500">
            BaseAgent · PromptLoader · LLM Client 플로우를 한 번의 호출로 검증합니다.
          </p>
          <HelloAgent />
        </div>
      </section>

      {/* CTA banner */}
      <section className="mt-10 rounded-2xl border border-ink-200 bg-white p-8 shadow-sm">
        <div className="flex flex-col items-start gap-6 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="font-display text-xl font-bold text-ink-900">
              지금 사업 아이디어를 검증해보세요
            </h3>
            <p className="mt-1 text-sm text-ink-500">
              아이디어 한 줄만 입력하면 Team 1이 추가 질문으로 명세를 완성해줍니다.
            </p>
          </div>
          <Link href="/sessions/new" className="sf-btn-primary">
            아이디어 제출하기
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
