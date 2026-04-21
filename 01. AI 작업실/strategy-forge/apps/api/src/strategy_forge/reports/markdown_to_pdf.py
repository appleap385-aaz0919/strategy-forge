"""Convert a Markdown business report to PDF.

WeasyPrint is an optional dependency (requires native GTK/cairo libraries on
Windows). If unavailable, this module raises ``PdfBackendUnavailable`` which
the API layer translates to a clear HTTP error with install instructions.
"""
from __future__ import annotations

import markdown as md_lib


class PdfBackendUnavailable(RuntimeError):
    """WeasyPrint (or its native dependencies) could not be imported."""


# NOTE: This template contains no Python format placeholders. We inject the
# body via ``str.replace`` to avoid KeyError when LLM-generated Markdown
# contains stray ``{...}`` sequences (M-P7-3).
_BODY_MARKER = "<!--SF_REPORT_BODY-->"

_HTML_TEMPLATE = f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8" />
<style>
  @page {{ size: A4; margin: 2cm; }}
  body {{
    font-family: "Malgun Gothic", "Nanum Gothic", "Apple SD Gothic Neo",
                 "-apple-system", sans-serif;
    font-size: 10.5pt;
    line-height: 1.55;
    color: #1e293b;
  }}
  h1 {{ font-size: 22pt; color: #0f172a; border-bottom: 3px solid #2563eb; padding-bottom: 0.25em; }}
  h2 {{ font-size: 16pt; color: #1e40af; margin-top: 1.2em; border-bottom: 1px solid #cbd5e1; padding-bottom: 0.15em; }}
  h3 {{ font-size: 13pt; color: #1e3a8a; margin-top: 1em; }}
  h4 {{ font-size: 11.5pt; color: #1e3a8a; }}
  p {{ margin: 0.5em 0; }}
  table {{ border-collapse: collapse; width: 100%; margin: 0.8em 0; font-size: 9.5pt; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 4px 8px; text-align: left; }}
  th {{ background: #eef2ff; color: #1e40af; }}
  ul, ol {{ margin: 0.4em 0 0.4em 1.4em; }}
  code {{ background: #f1f5f9; padding: 1px 4px; border-radius: 3px; font-size: 9pt; }}
  blockquote {{ border-left: 3px solid #3b82f6; margin: 0.7em 0; padding: 0.3em 0.8em; color: #475569; background: #f8fafc; }}
  hr {{ border: 0; border-top: 1px solid #cbd5e1; margin: 1em 0; }}
  strong {{ color: #1e293b; }}
</style>
</head>
<body>
{_BODY_MARKER}
</body>
</html>
"""


def markdown_to_pdf(md: str) -> bytes:
    """Render ``md`` to PDF bytes using WeasyPrint.

    Raises ``PdfBackendUnavailable`` if WeasyPrint is not installed.
    """
    try:
        # Lazy import — absent on fresh Windows installs.
        from weasyprint import HTML  # type: ignore[import-untyped]
    except Exception as exc:  # ImportError, OSError (missing GTK), etc.
        raise PdfBackendUnavailable(
            "WeasyPrint is not available. Install PDF support with:\n"
            "  pip install -e \".[pdf]\"\n"
            "On Windows, WeasyPrint also requires GTK3 runtime. See "
            "https://doc.courtbouillon.org/weasyprint/stable/first_steps.html"
        ) from exc

    html_body = md_lib.markdown(
        md,
        extensions=["tables", "fenced_code", "sane_lists", "toc"],
    )
    # Use str.replace instead of str.format so {...} in the body cannot
    # trigger a KeyError (M-P7-3).
    full_html = _HTML_TEMPLATE.replace(_BODY_MARKER, html_body)
    return HTML(string=full_html).write_pdf()
