"""Convert a Markdown business report to DOCX using python-docx.

Pure Python — no external binaries (unlike pypandoc). Covers the
subset of Markdown the Team 5 prompt emits: headings (# ~ ######),
paragraphs, bullet lists, numbered lists, simple tables, bold/italic
emphasis, blockquotes, horizontal rules.

Markdown features NOT supported: nested lists beyond depth 1, fenced
code blocks with syntax highlighting, footnotes, images. The Team 5
prompt does not emit those constructs.
"""
from __future__ import annotations

import io
import re

from docx import Document
from docx.document import Document as DocumentT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET_RE = re.compile(r"^\s*[-*+]\s+(.*)$")
_NUMBER_RE = re.compile(r"^\s*\d+\.\s+(.*)$")
_BLOCKQUOTE_RE = re.compile(r"^>\s*(.*)$")
_HR_RE = re.compile(r"^---+\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)+\|?\s*$")
_FENCE_RE = re.compile(r"^```[\w+-]*\s*$")

# Inline emphasis — applied inside paragraphs.
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")
_ITALIC_RE = re.compile(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)")
_CODE_RE = re.compile(r"`([^`]+)`")


def _split_table_cells(line: str) -> list[str]:
    raw = line.strip()
    if raw.startswith("|"):
        raw = raw[1:]
    if raw.endswith("|"):
        raw = raw[:-1]
    return [c.strip() for c in raw.split("|")]


def _apply_runs(paragraph, text: str) -> None:
    """Parse inline emphasis tokens and append styled runs to paragraph."""
    # Build a flat token list: [(text, bold, italic, code), ...]
    idx = 0
    tokens: list[tuple[str, bool, bool, bool]] = []
    # Simple sequential passes are fine for our bounded report sizes.
    # Walk through bold first, then italic, then code.
    pattern = re.compile(
        r"(\*\*.+?\*\*)"
        r"|(?<!\*)\*(?!\*)(?:.+?)\*(?!\*)"
        r"|`[^`]+`"
    )
    for match in pattern.finditer(text):
        start, end = match.span()
        if start > idx:
            tokens.append((text[idx:start], False, False, False))
        chunk = match.group(0)
        if chunk.startswith("**"):
            tokens.append((chunk[2:-2], True, False, False))
        elif chunk.startswith("`"):
            tokens.append((chunk[1:-1], False, False, True))
        else:
            tokens.append((chunk[1:-1], False, True, False))
        idx = end
    if idx < len(text):
        tokens.append((text[idx:], False, False, False))

    if not tokens:
        paragraph.add_run(text)
        return

    for chunk, bold, italic, code in tokens:
        run = paragraph.add_run(chunk)
        run.bold = bold
        run.italic = italic
        if code:
            run.font.name = "Consolas"
            run.font.size = Pt(9)


def _add_table(doc: DocumentT, header: list[str], rows: list[list[str]]) -> None:
    if not header:
        return
    table = doc.add_table(rows=1 + len(rows), cols=len(header))
    table.style = "Light Grid Accent 1"
    for col, cell_text in enumerate(header):
        cell = table.rows[0].cells[col]
        cell.text = ""
        p = cell.paragraphs[0]
        run = p.add_run(cell_text)
        run.bold = True
    for r_idx, row in enumerate(rows, start=1):
        for col in range(len(header)):
            text = row[col] if col < len(row) else ""
            cell = table.rows[r_idx].cells[col]
            cell.text = ""
            _apply_runs(cell.paragraphs[0], text)


def markdown_to_docx(md: str) -> bytes:
    """Render ``md`` to a ``.docx`` byte string."""
    doc = Document()
    # Default font for Korean + Latin
    normal = doc.styles["Normal"]
    normal.font.name = "Malgun Gothic"
    normal.font.size = Pt(11)

    lines = md.splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip()

        if not line.strip():
            i += 1
            continue

        if _HR_RE.match(line):
            doc.add_paragraph().add_run("—" * 40)
            i += 1
            continue

        # Fenced code block: collect all lines until the closing fence and
        # emit as a monospaced block so it isn't silently merged into prose
        # (M-P7-2).
        if _FENCE_RE.match(line):
            i += 1
            code_lines: list[str] = []
            while i < len(lines) and not _FENCE_RE.match(lines[i].rstrip()):
                code_lines.append(lines[i])
                i += 1
            if i < len(lines):
                i += 1  # consume closing fence
            if code_lines:
                p = doc.add_paragraph()
                run = p.add_run("\n".join(code_lines))
                run.font.name = "Consolas"
                run.font.size = Pt(9)
            continue

        h = _HEADING_RE.match(line)
        if h:
            level = min(len(h.group(1)), 6)
            doc.add_heading(h.group(2).strip(), level=level)
            i += 1
            continue

        q = _BLOCKQUOTE_RE.match(line)
        if q:
            p = doc.add_paragraph(style="Intense Quote")
            _apply_runs(p, q.group(1))
            i += 1
            continue

        # Table: current line starts with | and next line is the separator.
        if line.lstrip().startswith("|") and i + 1 < len(lines) and _TABLE_SEP_RE.match(lines[i + 1]):
            header = _split_table_cells(line)
            i += 2  # skip separator
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                rows.append(_split_table_cells(lines[i]))
                i += 1
            _add_table(doc, header, rows)
            continue

        b = _BULLET_RE.match(line)
        if b:
            p = doc.add_paragraph(style="List Bullet")
            _apply_runs(p, b.group(1))
            i += 1
            continue

        n = _NUMBER_RE.match(line)
        if n:
            p = doc.add_paragraph(style="List Number")
            _apply_runs(p, n.group(1))
            i += 1
            continue

        # Default: paragraph (may span multiple non-blank lines)
        buf = [line]
        i += 1
        while i < len(lines) and lines[i].strip() and not any(
            pattern.match(lines[i])
            for pattern in (
                _HEADING_RE,
                _BULLET_RE,
                _NUMBER_RE,
                _BLOCKQUOTE_RE,
                _HR_RE,
                _FENCE_RE,
            )
        ) and not lines[i].lstrip().startswith("|"):
            buf.append(lines[i].rstrip())
            i += 1
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        _apply_runs(p, " ".join(buf))

    buf_out = io.BytesIO()
    doc.save(buf_out)
    return buf_out.getvalue()
