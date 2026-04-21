"""Final report download endpoints (MD / DOCX / PDF)."""
from __future__ import annotations

from fastapi import APIRouter, Cookie, Depends, HTTPException
from fastapi.responses import PlainTextResponse, Response, StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from strategy_forge.db.session import get_session as get_db
from strategy_forge.models.session import AgentOutput, Session
from strategy_forge.reports.markdown_to_docx import markdown_to_docx
from strategy_forge.reports.markdown_to_pdf import (
    PdfBackendUnavailable,
    markdown_to_pdf,
)

router = APIRouter(prefix="/sessions", tags=["reports"])


async def _load_session(
    db: AsyncSession, session_id: str, anon_user_id: str
) -> Session:
    res = await db.execute(select(Session).where(Session.id == session_id))
    session = res.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="session not found")
    if session.anon_user_id != anon_user_id:
        raise HTTPException(status_code=403, detail="forbidden")
    return session


async def _latest_report_md(db: AsyncSession, session_id: str) -> tuple[str, str]:
    """Return (content_md, short_session_id) for the latest Team 5 output."""
    res = await db.execute(
        select(AgentOutput)
        .where(
            AgentOutput.session_id == session_id,
            AgentOutput.agent_name == "Team5_Reporter",
        )
        .order_by(AgentOutput.created_at.desc())
        .limit(1)
    )
    output = res.scalar_one_or_none()
    if not output or not output.content_md:
        raise HTTPException(
            status_code=404,
            detail="no final report available — run the pipeline through Team 5 first",
        )
    return output.content_md, session_id[:8]


def _require_cookie(sf_anon_id: str | None) -> str:
    if not sf_anon_id:
        raise HTTPException(status_code=401, detail="missing anon cookie")
    return sf_anon_id


@router.get("/{session_id}/report.md", response_class=PlainTextResponse)
async def download_report_md(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> PlainTextResponse:
    anon_id = _require_cookie(sf_anon_id)
    session = await _load_session(db, session_id, anon_id)
    md, short = await _latest_report_md(db, session.id)
    filename = f"strategy-forge-report-{short}.md"
    return PlainTextResponse(
        content=md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{session_id}/report.docx")
async def download_report_docx(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    anon_id = _require_cookie(sf_anon_id)
    session = await _load_session(db, session_id, anon_id)
    md, short = await _latest_report_md(db, session.id)
    data = markdown_to_docx(md)
    filename = f"strategy-forge-report-{short}.docx"
    return StreamingResponse(
        iter([data]),
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{session_id}/report.pdf")
async def download_report_pdf(
    session_id: str,
    sf_anon_id: str | None = Cookie(default=None),
    db: AsyncSession = Depends(get_db),
) -> Response:
    anon_id = _require_cookie(sf_anon_id)
    session = await _load_session(db, session_id, anon_id)
    md, short = await _latest_report_md(db, session.id)
    try:
        data = markdown_to_pdf(md)
    except PdfBackendUnavailable as exc:
        raise HTTPException(status_code=501, detail=str(exc)) from exc
    filename = f"strategy-forge-report-{short}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
