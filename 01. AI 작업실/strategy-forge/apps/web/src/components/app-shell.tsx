"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { LogoMark, Sparkles } from "@/components/icons";

/**
 * Global page chrome: sticky top nav + content container.
 * Every page should wrap its body in <AppShell>.
 */
export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const onNewSession = pathname === "/sessions/new";

  return (
    <div className="flex min-h-screen flex-col bg-ink-50">
      <header className="sticky top-0 z-40 border-b border-ink-200 bg-white/80 backdrop-blur-md">
        <div className="mx-auto flex h-14 max-w-7xl items-center gap-4 px-6">
          <Link
            href="/"
            className="flex items-center gap-2 transition-opacity hover:opacity-80"
          >
            <LogoMark className="h-7 w-7" />
            <div className="flex flex-col leading-none">
              <span className="text-sm font-bold tracking-tight text-ink-900">
                StrategyForge
              </span>
              <span className="text-[10px] font-medium uppercase tracking-wider text-ink-400">
                Business Intelligence
              </span>
            </div>
          </Link>

          <nav className="ml-6 flex items-center gap-1 text-sm">
            <Link
              href="/"
              className={`rounded-md px-3 py-1.5 font-medium transition-colors ${
                pathname === "/"
                  ? "bg-brand-50 text-brand-800"
                  : "text-ink-600 hover:bg-ink-100"
              }`}
            >
              대시보드
            </Link>
          </nav>

          <div className="ml-auto flex items-center gap-2">
            {!onNewSession && (
              <Link href="/sessions/new" className="sf-btn-primary">
                <Sparkles className="h-4 w-4" />새 분석 시작
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="flex-1">{children}</main>

      <footer className="border-t border-ink-200 bg-white/60 py-4">
        <div className="mx-auto max-w-7xl px-6 text-xs text-ink-500">
          <div className="flex items-center justify-between">
            <span>
              StrategyForge · 신사업 전략 검토 멀티 에이전트 시스템
            </span>
            <span className="font-mono">v0.1.0 · Phase 0~8 · Bridge/API/Mock</span>
          </div>
        </div>
      </footer>
    </div>
  );
}
