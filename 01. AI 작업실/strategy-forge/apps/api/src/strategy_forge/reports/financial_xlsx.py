"""Generate a financial model XLSX from Team 3 structured output.

Sheets:
1. Summary — Unit Economics + Scorecard
2. Financials — 3 scenarios (Bear/Base/Bull), Year1~Year3 revenue/EBITDA
3. Assumptions — narrative notes (pulled from ``content_md`` if provided)
"""
from __future__ import annotations

import io
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


def _header(ws, row: int, title: str, width: int = 6) -> None:
    cell = ws.cell(row=row, column=1, value=title)
    cell.font = Font(bold=True, size=12, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1D4ED8")
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=width)
    cell.alignment = Alignment(horizontal="left", vertical="center")


def _apply_table_border(ws, start_row: int, end_row: int, start_col: int, end_col: int) -> None:
    thin = Side(border_style="thin", color="CBD5E1")
    for r in range(start_row, end_row + 1):
        for c in range(start_col, end_col + 1):
            ws.cell(row=r, column=c).border = Border(
                top=thin, bottom=thin, left=thin, right=thin
            )


def _krw(value: Any) -> str:
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        return str(value)
    return f"{n:,}"


def build_financial_workbook(structured: dict[str, Any], *, session_id: str | None = None) -> bytes:
    wb = Workbook()

    # ---- Summary ----
    ws = wb.active
    ws.title = "Summary"
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 22

    _header(ws, 1, f"StrategyForge · 재무 모델 · {session_id or ''}", width=2)

    ue = structured.get("unit_economics", {}) or {}
    ws.append([])
    ws.append(["Unit Economics", "값"])
    ws.cell(row=3, column=1).font = Font(bold=True)
    ws.cell(row=3, column=2).font = Font(bold=True)

    rows = [
        ("ARPU (월, KRW)", _krw(ue.get("arpu_monthly_krw"))),
        ("CAC (KRW)", _krw(ue.get("cac_krw"))),
        ("LTV (KRW)", _krw(ue.get("ltv_krw"))),
        ("LTV / CAC", ue.get("ltv_cac_ratio", "")),
        ("Payback (개월)", ue.get("payback_months", "")),
        ("Gross Margin (%)", ue.get("gross_margin_pct", "")),
    ]
    for k, v in rows:
        ws.append([k, v])
    _apply_table_border(ws, 3, 3 + len(rows), 1, 2)

    # Scorecard
    ws.append([])
    start_sc = ws.max_row + 1
    sc = structured.get("scorecard", {}) or {}
    ws.append(["스코어카드 영역", "점수"])
    ws.cell(row=start_sc, column=1).font = Font(bold=True)
    ws.cell(row=start_sc, column=2).font = Font(bold=True)
    for label, key in [
        ("시장 매력도 (20)", "market_attractiveness"),
        ("수익성 (20)", "profitability"),
        ("성장성 (15)", "growth"),
        ("경쟁우위 (15)", "competitive_edge"),
        ("실행가능성 (10)", "executability"),
        ("자본효율 (10)", "capital_efficiency"),
        ("리스크 (10)", "risk"),
        ("총점 (100)", "total"),
    ]:
        ws.append([label, sc.get(key, "")])
    _apply_table_border(ws, start_sc, ws.max_row, 1, 2)

    # Recommendation
    ws.append([])
    ws.append(["권고", structured.get("recommendation", "")])
    ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
    ws.cell(row=ws.max_row, column=2).font = Font(bold=True, color="059669")

    # ---- Financials ----
    fin_ws = wb.create_sheet("Financials")
    for col, w in zip("ABCDE", [14, 18, 18, 18, 20]):
        fin_ws.column_dimensions[col].width = w
    _header(fin_ws, 1, "3시나리오 재무 추정 (KRW)", width=5)

    fin_ws.append([])
    fin_ws.append(["시나리오", "1년차 매출", "3년차 매출", "3년차 EBITDA", "비고"])
    fin_ws.cell(row=3, column=1).font = Font(bold=True)
    header_fill = PatternFill("solid", fgColor="E0E7FF")
    for c in range(1, 6):
        fin_ws.cell(row=3, column=c).fill = header_fill
        fin_ws.cell(row=3, column=c).font = Font(bold=True)

    financials = structured.get("financials", {}) or {}
    for scenario_key, label, note in [
        ("bear", "Bear (보수)", "하방 가정"),
        ("base", "Base (중립)", "권장 운영 가정"),
        ("bull", "Bull (낙관)", "상방 잠재"),
    ]:
        f = financials.get(scenario_key, {}) or {}
        fin_ws.append([
            label,
            _krw(f.get("year1_revenue_krw")),
            _krw(f.get("year3_revenue_krw")),
            _krw(f.get("year3_ebitda_krw")),
            note,
        ])
    _apply_table_border(fin_ws, 3, fin_ws.max_row, 1, 5)

    # Investment
    inv = structured.get("investment", {}) or {}
    fin_ws.append([])
    fin_ws.append(["Investment KPI", "값"])
    fin_ws.cell(row=fin_ws.max_row, column=1).font = Font(bold=True)
    for label, key, suffix in [
        ("IRR", "irr_pct", "%"),
        ("NPV (KRW)", "npv_krw", ""),
        ("Payback (years)", "payback_years", ""),
    ]:
        raw = inv.get(key, "")
        val = _krw(raw) if key == "npv_krw" else raw
        fin_ws.append([label, f"{val}{suffix}" if val != "" else ""])

    # ---- Kill Criteria ----
    kc_ws = wb.create_sheet("KillCriteria")
    kc_ws.column_dimensions["A"].width = 60
    _header(kc_ws, 1, "Kill Criteria — 중단 기준", width=1)
    kc_ws.append([])
    for criterion in structured.get("kill_criteria", []) or []:
        kc_ws.append([f"• {criterion}"])

    # ---- Return bytes ----
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
