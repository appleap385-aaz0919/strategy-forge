"use client";

import { useEffect, useMemo, useState } from "react";
import { api, reportUrls } from "@/lib/api";

type Heading = { id: string; text: string; level: number };

export function ReportViewer({ sessionId }: { sessionId: string }) {
  const [md, setMd] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const urls = reportUrls(sessionId);

  useEffect(() => {
    api
      .getReportMarkdown(sessionId)
      .then(setMd)
      .catch((err) =>
        setError(err instanceof Error ? err.message : String(err)),
      );
  }, [sessionId]);

  const rendered = useMemo(() => renderMarkdown(md ?? ""), [md]);

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-5 text-sm text-red-700">
        보고서 로드 실패: {error}
      </div>
    );
  }
  if (!md) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-5 text-sm text-slate-500">
        보고서 로딩 중...
      </div>
    );
  }

  function printReport() {
    // Browser-native print-to-PDF. The @media print CSS below hides
    // every element except `.report-print-area`, so the save dialog
    // contains only the report body.
    if (typeof window !== "undefined") {
      window.print();
    }
  }

  return (
    <div className="space-y-4">
      <div className="report-no-print flex flex-wrap gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-4">
        <div className="w-full text-sm font-semibold text-emerald-900">
          ✅ 최종 보고서 준비 완료 — 다운로드
        </div>
        <a
          href={urls.md}
          className="rounded-md bg-slate-700 px-3 py-1.5 text-xs font-medium text-white hover:bg-slate-800"
        >
          📄 Markdown
        </a>
        <button
          type="button"
          onClick={printReport}
          className="rounded-md bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700"
          title="브라우저 인쇄 대화상자 → '대상: PDF로 저장' 선택"
        >
          📕 PDF (인쇄)
        </button>
        <a
          href={urls.docx}
          className="rounded-md bg-blue-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-blue-700"
        >
          📘 DOCX
        </a>
        <a
          href={urls.xlsx}
          className="rounded-md bg-green-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-green-700"
        >
          📊 재무 XLSX
        </a>
        <span className="w-full text-[11px] text-emerald-700">
          💡 PDF는 브라우저 인쇄(Ctrl+P)로 생성됩니다. 대화상자에서
          <strong> 대상 = "PDF로 저장"</strong>을 선택하세요.
        </span>
      </div>

      <div className="grid gap-4 md:grid-cols-[220px_1fr]">
        {/* Sticky TOC */}
        <aside className="report-no-print md:sticky md:top-4 md:h-fit md:max-h-[80vh] md:overflow-auto rounded-xl border border-slate-200 bg-white p-4 text-xs">
          <div className="mb-2 font-semibold text-slate-800">목차</div>
          <ol className="space-y-1">
            {rendered.headings.map((h) => (
              <li
                key={h.id}
                className={`${h.level === 2 ? "pl-0 font-medium" : "pl-3 text-slate-500"}`}
              >
                <a
                  href={`#${h.id}`}
                  className="hover:text-brand-700 hover:underline"
                >
                  {h.text}
                </a>
              </li>
            ))}
          </ol>
        </aside>

        <article
          className="report-prose report-print-area max-w-none rounded-xl border border-slate-200 bg-white p-6 text-sm leading-relaxed text-slate-800"
          dangerouslySetInnerHTML={{ __html: rendered.html }}
        />
      </div>

      <style jsx global>{`
        .report-prose h1 {
          font-size: 1.9rem;
          font-weight: 700;
          color: #0f172a;
          border-bottom: 3px solid #2563eb;
          padding-bottom: 0.2em;
          margin: 0 0 0.8em;
        }
        .report-prose h2 {
          font-size: 1.35rem;
          font-weight: 700;
          color: #1e40af;
          border-bottom: 1px solid #cbd5e1;
          padding-bottom: 0.15em;
          margin: 1.8em 0 0.6em;
          scroll-margin-top: 1rem;
        }
        .report-prose h3 {
          font-size: 1.1rem;
          font-weight: 600;
          color: #1e3a8a;
          margin: 1.2em 0 0.4em;
          scroll-margin-top: 1rem;
        }
        .report-prose h4 {
          font-size: 0.98rem;
          font-weight: 600;
          color: #1e3a8a;
          margin: 0.9em 0 0.3em;
        }
        .report-prose p {
          margin: 0.5em 0;
        }
        .report-prose table {
          border-collapse: collapse;
          width: 100%;
          margin: 0.8em 0;
          font-size: 0.85rem;
        }
        .report-prose th,
        .report-prose td {
          border: 1px solid #cbd5e1;
          padding: 4px 8px;
          text-align: left;
        }
        .report-prose th {
          background: #eef2ff;
          color: #1e40af;
        }
        .report-prose ul,
        .report-prose ol {
          margin: 0.4em 0 0.4em 1.4em;
        }
        .report-prose li {
          margin: 0.15em 0;
        }
        .report-prose code {
          background: #f1f5f9;
          padding: 1px 4px;
          border-radius: 3px;
          font-size: 0.85em;
        }
        .report-prose blockquote {
          border-left: 3px solid #3b82f6;
          margin: 0.7em 0;
          padding: 0.3em 0.8em;
          color: #475569;
          background: #f8fafc;
        }
        .report-prose hr {
          border: 0;
          border-top: 1px solid #cbd5e1;
          margin: 1.2em 0;
        }
        .report-prose strong {
          color: #0f172a;
        }
      `}</style>
    </div>
  );
}

// ---------------------------------------------------------------------------
// Minimal Markdown → HTML renderer (subset used by Team 5 output).
// Pure client-side; no external deps. Handles: ATX headings, paragraphs,
// bullet/numbered lists, tables, blockquotes, bold, italic, code, hr.
// ---------------------------------------------------------------------------

function escapeHtml(s: string): string {
  return s
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function inline(s: string): string {
  return escapeHtml(s)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*(?!\*)([^*\n]+?)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

function slugify(s: string, seen: Set<string>): string {
  const base = s
    .trim()
    .toLowerCase()
    .replace(/[^\w\s가-힣]/g, "")
    .replace(/\s+/g, "-")
    .slice(0, 60);
  let id = base || "section";
  let i = 1;
  while (seen.has(id)) {
    id = `${base}-${i++}`;
  }
  seen.add(id);
  return id;
}

function renderMarkdown(md: string): { html: string; headings: Heading[] } {
  const lines = md.split(/\r?\n/);
  const out: string[] = [];
  const headings: Heading[] = [];
  const seen = new Set<string>();
  let i = 0;

  const flushList = (type: "ul" | "ol", items: string[]) => {
    if (!items.length) return;
    out.push(`<${type}>`);
    for (const it of items) out.push(`<li>${inline(it)}</li>`);
    out.push(`</${type}>`);
  };

  while (i < lines.length) {
    const line = lines[i];
    const trimmed = line.trim();

    if (!trimmed) {
      i++;
      continue;
    }

    if (/^---+$/.test(trimmed)) {
      out.push("<hr />");
      i++;
      continue;
    }

    const h = /^(#{1,6})\s+(.*)$/.exec(trimmed);
    if (h) {
      const level = h[1].length;
      const text = h[2].trim();
      const id = slugify(text, seen);
      if (level === 2 || level === 3) {
        headings.push({ id, text, level });
      }
      out.push(`<h${level} id="${id}">${inline(text)}</h${level}>`);
      i++;
      continue;
    }

    // Table: `| ... |` with separator on next line.
    if (
      trimmed.startsWith("|") &&
      i + 1 < lines.length &&
      /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$/.test(lines[i + 1])
    ) {
      const splitRow = (row: string): string[] => {
        const s = row.trim().replace(/^\|/, "").replace(/\|$/, "");
        return s.split("|").map((c) => c.trim());
      };
      const header = splitRow(lines[i]);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(splitRow(lines[i]));
        i++;
      }
      out.push("<table><thead><tr>");
      for (const c of header) out.push(`<th>${inline(c)}</th>`);
      out.push("</tr></thead><tbody>");
      for (const r of rows) {
        out.push("<tr>");
        for (let c = 0; c < header.length; c++)
          out.push(`<td>${inline(r[c] ?? "")}</td>`);
        out.push("</tr>");
      }
      out.push("</tbody></table>");
      continue;
    }

    if (trimmed.startsWith("> ")) {
      const buf: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith(">")) {
        buf.push(lines[i].replace(/^\s*>\s?/, ""));
        i++;
      }
      out.push(`<blockquote>${inline(buf.join(" "))}</blockquote>`);
      continue;
    }

    if (/^[-*+]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*+]\s+/, ""));
        i++;
      }
      flushList("ul", items);
      continue;
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ""));
        i++;
      }
      flushList("ol", items);
      continue;
    }

    // Paragraph (may span multiple non-blank lines)
    const buf: string[] = [trimmed];
    i++;
    while (
      i < lines.length &&
      lines[i].trim() &&
      !/^#{1,6}\s/.test(lines[i]) &&
      !/^[-*+]\s+/.test(lines[i]) &&
      !/^\d+\.\s+/.test(lines[i]) &&
      !lines[i].trim().startsWith(">") &&
      !lines[i].trim().startsWith("|") &&
      !/^---+$/.test(lines[i].trim())
    ) {
      buf.push(lines[i].trim());
      i++;
    }
    out.push(`<p>${inline(buf.join(" "))}</p>`);
  }

  return { html: out.join("\n"), headings };
}
