"""Render outputs/<run_name>/REPORT.md → outputs/<run_name>/REPORT.html.

Single self-contained HTML file with:
  - base64-embedded PNG figures (so the file is portable on its own)
  - MultiQC / Quarto-inspired styling (sticky sidebar TOC, callouts, zebra tables)
  - Summary cards built from summary.json
  - No external CSS/JS (works offline, scp-able to a colleague)

Usage from a kernel cell:

    from omicos_skill_resource import skill_resource
    code = skill_resource("report-html-generation", "assets/make_html_report.py")
    exec(code)
    make_html_report("outputs/<run_name>")

Or directly:

    exec(open("/path/to/make_html_report.py").read())
    make_html_report("outputs/<run_name>")

The function returns the absolute path of the written REPORT.html.
"""

from __future__ import annotations

import base64
import html
import json
import os
import re
import sys
from pathlib import Path


# ----------------------------------------------------------------------
# Markdown rendering (use python-markdown if installed, fall back to a
# small in-house renderer that handles the REPORT.md schema)
# ----------------------------------------------------------------------

def _render_markdown(md_text: str) -> str:
    try:
        import markdown  # type: ignore
        return markdown.markdown(
            md_text,
            extensions=["tables", "fenced_code", "toc", "sane_lists"],
        )
    except ImportError:
        return _render_markdown_minimal(md_text)


def _render_markdown_minimal(md_text: str) -> str:
    """Hand-rolled fallback covering REPORT.md's schema (headings, tables,
    bold/italic, code, images, lists). Not a general markdown engine.
    """
    out: list[str] = []
    lines = md_text.splitlines()
    i = 0
    in_code = False
    in_table = False
    table_rows: list[list[str]] = []
    in_ul = False
    in_ol = False

    def close_lists() -> None:
        nonlocal in_ul, in_ol
        if in_ul:
            out.append("</ul>")
            in_ul = False
        if in_ol:
            out.append("</ol>")
            in_ol = False

    def flush_table() -> None:
        nonlocal in_table, table_rows
        if not table_rows:
            in_table = False
            return
        header = table_rows[0]
        body = table_rows[2:] if len(table_rows) > 1 else []
        out.append('<div class="table-wrap"><table>')
        out.append("<thead><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in header) + "</tr></thead>")
        if body:
            out.append("<tbody>")
            for row in body:
                out.append("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in row) + "</tr>")
            out.append("</tbody>")
        out.append("</table></div>")
        table_rows = []
        in_table = False

    while i < len(lines):
        raw = lines[i]
        line = raw.rstrip("\n")

        # Fenced code
        if line.startswith("```"):
            close_lists()
            if in_table:
                flush_table()
            if not in_code:
                lang = line[3:].strip()
                out.append(f'<pre><code class="lang-{html.escape(lang)}">')
                in_code = True
            else:
                out.append("</code></pre>")
                in_code = False
            i += 1
            continue
        if in_code:
            out.append(html.escape(line))
            i += 1
            continue

        # Table row
        if "|" in line and line.strip().startswith("|") and line.strip().endswith("|"):
            close_lists()
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            table_rows.append(cells)
            in_table = True
            i += 1
            continue
        elif in_table:
            flush_table()

        stripped = line.strip()

        # Heading
        m = re.match(r"^(#{1,6})\s+(.*)$", stripped)
        if m:
            close_lists()
            level = len(m.group(1))
            text = m.group(2)
            slug = _slugify(text)
            out.append(f'<h{level} id="{slug}">{_inline(text)}</h{level}>')
            i += 1
            continue

        # Image-only line  ![alt](url)
        m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)\s*$", stripped)
        if m:
            close_lists()
            alt = html.escape(m.group(1))
            src = html.escape(m.group(2))
            out.append(f'<figure><img alt="{alt}" src="{src}"><figcaption>{alt}</figcaption></figure>')
            i += 1
            continue

        # Unordered list
        m = re.match(r"^[-*]\s+(.*)$", stripped)
        if m:
            if not in_ul:
                close_lists()
                out.append("<ul>")
                in_ul = True
            out.append(f"<li>{_inline(m.group(1))}</li>")
            i += 1
            continue

        # Ordered list
        m = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m:
            if not in_ol:
                close_lists()
                out.append("<ol>")
                in_ol = True
            out.append(f"<li>{_inline(m.group(2))}</li>")
            i += 1
            continue

        # Blank line
        if not stripped:
            close_lists()
            i += 1
            continue

        # Paragraph
        close_lists()
        out.append(f"<p>{_inline(stripped)}</p>")
        i += 1

    if in_table:
        flush_table()
    close_lists()
    if in_code:
        out.append("</code></pre>")
    return "\n".join(out)


_INLINE_PATTERNS = [
    (re.compile(r"`([^`]+)`"), r"<code>\1</code>"),
    (re.compile(r"\*\*([^*]+)\*\*"), r"<strong>\1</strong>"),
    (re.compile(r"__([^_]+)__"), r"<strong>\1</strong>"),
    (re.compile(r"\*([^*]+)\*"), r"<em>\1</em>"),
    (re.compile(r"!\[([^\]]*)\]\(([^)]+)\)"), r'<img alt="\1" src="\2">'),
    (re.compile(r"\[([^\]]+)\]\(([^)]+)\)"), r'<a href="\2">\1</a>'),
]


def _inline(text: str) -> str:
    safe = html.escape(text, quote=False)
    for pattern, repl in _INLINE_PATTERNS:
        safe = pattern.sub(repl, safe)
    return safe


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "section"


# ----------------------------------------------------------------------
# Image inlining (PNG → base64 data: URLs so the HTML is self-contained)
# ----------------------------------------------------------------------

_IMG_EXT_MIME = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".webp": "image/webp",
}


def _inline_images(rendered_html: str, run_dir: Path) -> str:
    def repl(match: re.Match) -> str:
        full = match.group(0)
        src = match.group(1)
        if src.startswith(("http://", "https://", "data:")):
            return full
        path = (run_dir / src).resolve()
        if not path.exists() or not path.is_file():
            return full
        mime = _IMG_EXT_MIME.get(path.suffix.lower())
        if mime is None:
            return full
        try:
            data = base64.b64encode(path.read_bytes()).decode("ascii")
        except OSError:
            return full
        new_src = f"data:{mime};base64,{data}"
        return full.replace(f'src="{src}"', f'src="{new_src}"', 1)

    return re.sub(r'<img[^>]+src="([^"]+)"[^>]*>', repl, rendered_html)


# ----------------------------------------------------------------------
# TOC + summary cards
# ----------------------------------------------------------------------

def _extract_toc(rendered_html: str, logo_svg: str = "") -> str:
    items: list[tuple[int, str, str]] = []
    for m in re.finditer(r'<h([1-6]) id="([^"]+)">(.*?)</h\1>', rendered_html, re.DOTALL):
        level = int(m.group(1))
        if level == 1:
            continue  # skip page title
        slug = m.group(2)
        # Strip inline tags, then unescape entities so `FDR &lt; 0.05` doesn't
        # become `FDR &amp;lt; 0.05` after we re-escape for the <a> body.
        text = html.unescape(re.sub(r"<[^>]+>", "", m.group(3)))
        items.append((level, slug, text.strip()))
    if not items and not logo_svg:
        return ""
    out = ['<nav class="toc" aria-label="Table of contents">']
    if logo_svg:
        out.append(f'<div class="brand" aria-label="PrimorDecode">{logo_svg}</div>')
    if items:
        out.append('<div class="toc-title">Contents</div><ul>')
        for level, slug, text in items:
            cls = f"toc-l{level}"
            out.append(f'<li class="{cls}"><a href="#{slug}">{html.escape(text)}</a></li>')
        out.append("</ul>")
    out.append("</nav>")
    return "\n".join(out)


def _summary_cards(summary: dict) -> str:
    """Build the top-of-page stat strip from summary.json.

    Two modes, no domain assumptions baked in:

    1. **Explicit** — if summary.json contains a `_cards` array, render
       exactly those entries in that order. Each entry is
       `{"key": str, "label": str}` (label optional, defaults to a
       prettified key). This is what `bulk_rna_analyst` uses to get the
       polished `|log2FC| ≥ 1.0` / `padj < 0.05` labels.
    2. **Auto-discover** — otherwise, scan top-level scalar fields
       (str / int / float / bool, skipping None, lists, dicts, and keys
       starting with `_`). Show them in summary.json's key order with
       keys prettified (`n_marker_genes` → "N marker genes"). Lets a
       single-cell / spatial / proteomics pipeline ship its own
       summary.json without editing this helper.

    A `sample_size_warning` field (or any `*_warning` field) becomes a
    yellow callout under the cards.
    """
    if not summary:
        return ""

    explicit = summary.get("_cards")
    entries: list[tuple[str, object]] = []  # (label, raw_value)

    if isinstance(explicit, list):
        for spec in explicit:
            if not isinstance(spec, dict):
                continue
            key = spec.get("key")
            if not key or summary.get(key) is None:
                continue
            label = spec.get("label") or _prettify_key(str(key))
            entries.append((label, summary[key]))
    else:
        # Auto-discover: avoid creating a wall of cards. Skip identifier-ish
        # fields (run_name / input_file / contrast) that don't read well as
        # stats, drop long strings that blow out the card layout, and cap at
        # MAX_AUTO_CARDS. Pipelines that want more control should declare
        # `_cards` explicitly.
        MAX_AUTO_CARDS = 8
        MAX_VALUE_CHARS = 24
        identifier_suffixes = ("_id", "_name", "_path", "_file", "_dir", "_uuid", "_run")
        for key, value in summary.items():
            if len(entries) >= MAX_AUTO_CARDS:
                break
            if key.startswith("_"):
                continue
            if key.endswith("_warning"):
                continue
            if value is None:
                continue
            if isinstance(value, (list, dict, tuple, set)):
                continue
            if any(key.lower().endswith(s) or key.lower() == s.lstrip("_")
                   for s in identifier_suffixes):
                continue
            if isinstance(value, str) and len(value) > MAX_VALUE_CHARS:
                continue
            entries.append((_prettify_key(key), value))

    if not entries:
        warnings = _render_warnings(summary)
        return warnings

    rows = []
    for label, value in entries:
        if isinstance(value, float):
            display = f"{value:g}"
        elif isinstance(value, bool):
            display = "yes" if value else "no"
        else:
            display = str(value)
        rows.append(
            f'<div class="card"><div class="card-label">{html.escape(label)}</div>'
            f'<div class="card-value">{html.escape(display)}</div></div>'
        )

    return f'<section class="summary-cards">{"".join(rows)}</section>{_render_warnings(summary)}'


def _prettify_key(key: str) -> str:
    """`n_marker_genes` → "N marker genes" — readable fallback label."""
    return key.replace("_", " ").strip().capitalize() or key


def _render_warnings(summary: dict) -> str:
    """Render any `*_warning` field as a yellow callout, in key order."""
    out = []
    for key, value in summary.items():
        if not key.endswith("_warning") or not value:
            continue
        label = _prettify_key(key)
        out.append(
            '<div class="callout callout-warn">'
            f'<strong>{html.escape(label)}: </strong>'
            f"{html.escape(str(value))}"
            "</div>"
        )
    return "".join(out)


# ----------------------------------------------------------------------
# Page template
# ----------------------------------------------------------------------

_CSS = """
:root{
  --fg:#1f2328; --muted:#57606a; --bg:#ffffff; --panel:#f6f8fa;
  --border:#d0d7de; --link:#0969da; --accent:#6366f1;
  --warn-bg:#fff8c5; --warn-bd:#d4a72c;
  --good-bg:#dafbe1; --good-bd:#1f883d;
}
@media (prefers-color-scheme: dark){
  :root{
    --fg:#e6edf3; --muted:#8b949e; --bg:#0d1117; --panel:#161b22;
    --border:#30363d; --link:#58a6ff; --accent:#a5b4fc;
    --warn-bg:#3a2c00; --warn-bd:#bb8009;
    --good-bg:#0f2f1a; --good-bd:#238636;
  }
}
*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{
  margin:0; background:var(--bg); color:var(--fg);
  font-family: -apple-system,BlinkMacSystemFont,"Segoe UI","Inter","Helvetica Neue",Arial,sans-serif;
  font-size:15px; line-height:1.6;
}
.layout{display:grid; grid-template-columns: 240px minmax(0,1fr); gap:0; min-height:100vh}
.toc{
  position:sticky; top:0; align-self:start; height:100vh; overflow-y:auto;
  padding:24px 16px; border-right:1px solid var(--border);
  background:var(--panel); font-size:13px;
}
.toc-title{font-weight:600; color:var(--muted); text-transform:uppercase; letter-spacing:.08em; font-size:11px; margin-bottom:10px}
.toc ul{list-style:none; margin:0; padding:0}
.toc li{margin:2px 0}
.toc a{color:var(--fg); text-decoration:none; display:block; padding:3px 8px; border-radius:5px}
.toc a:hover{background:var(--bg); color:var(--link)}
.toc .toc-l2{font-weight:500}
.toc .toc-l3{padding-left:12px; color:var(--muted)}
.toc .toc-l4{padding-left:24px; color:var(--muted); font-size:12px}
.brand{margin:0 0 18px 4px}
.brand svg{display:block; width:160px; height:auto; max-width:100%}
.footer-brand{display:flex; align-items:center; justify-content:center; gap:10px; flex-wrap:wrap}
.footer-brand svg{width:110px; height:auto; opacity:.7}
@media (prefers-color-scheme: dark){
  .brand svg, .footer-brand svg{filter:invert(.92) hue-rotate(180deg)}
}
.main{padding:40px 56px; max-width:880px; width:100%; margin:0 auto}
h1,h2,h3,h4{font-weight:600; line-height:1.25; margin:1.6em 0 .6em}
h1{font-size:28px; margin-top:0; border-bottom:1px solid var(--border); padding-bottom:.4em}
h2{font-size:22px; border-bottom:1px solid var(--border); padding-bottom:.3em}
h3{font-size:17px}
h4{font-size:15px; color:var(--muted)}
p{margin:.6em 0}
a{color:var(--link); text-decoration:none}
a:hover{text-decoration:underline}
code{background:var(--panel); padding:1px 6px; border-radius:4px; font-size:.88em; font-family: ui-monospace,"SF Mono","Menlo","Consolas",monospace}
pre{background:var(--panel); border:1px solid var(--border); border-radius:8px; padding:14px; overflow-x:auto; font-size:13px; line-height:1.5}
pre code{background:transparent; padding:0}
.table-wrap{overflow-x:auto; margin:.8em 0}
table{border-collapse:collapse; width:100%; font-size:14px}
th,td{padding:8px 12px; border-bottom:1px solid var(--border); text-align:left; vertical-align:top}
thead th{background:var(--panel); font-weight:600}
tbody tr:hover{background:var(--panel)}
figure{margin:1.2em 0; padding:14px; border:1px solid var(--border); border-radius:10px; background:var(--bg)}
figure img{display:block; max-width:100%; height:auto; margin:0 auto; border-radius:6px}
figcaption{color:var(--muted); font-size:13px; text-align:center; margin-top:8px}
.summary-cards{display:grid; grid-template-columns: repeat(auto-fit,minmax(140px,1fr)); gap:12px; margin:18px 0 24px}
.card{padding:14px 16px; border:1px solid var(--border); border-radius:10px; background:var(--panel); min-width:0}
.card-label{font-size:11px; text-transform:uppercase; letter-spacing:.08em; color:var(--muted); margin-bottom:4px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap}
.card-value{font-size:20px; font-weight:600; word-break:break-word; overflow-wrap:anywhere; line-height:1.2}
.callout{padding:12px 16px; border-left:4px solid var(--accent); background:var(--panel); border-radius:6px; margin:1em 0}
.callout-warn{border-left-color:var(--warn-bd); background:var(--warn-bg)}
.callout-good{border-left-color:var(--good-bd); background:var(--good-bg)}
.meta{color:var(--muted); font-size:13px; margin-top:-8px; margin-bottom:24px}
.footer{margin-top:60px; padding-top:20px; border-top:1px solid var(--border); color:var(--muted); font-size:12px; text-align:center}
.footer-brand-zh{font-weight:600; color:var(--fg); letter-spacing:.02em}
.footer-meta{margin-top:8px; font-size:11px; opacity:.7}
@media (max-width: 900px){
  .layout{grid-template-columns:1fr}
  .toc{position:relative; height:auto; border-right:none; border-bottom:1px solid var(--border)}
  .main{padding:24px}
}
"""


_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<div class="layout">
{toc}
<main class="main">
{body}
<div class="footer">
  <div class="footer-brand">{logo}<span class="footer-brand-zh">源境解码 · PrimorDecode 出品</span></div>
  <div class="footer-meta">Powered by OmicVerse · Generated by {agent} · report-html-generation</div>
</div>
</main>
</div>
</body>
</html>
"""


def _load_logo() -> str:
    """Read primordecode_logo.svg from the skill assets dir, return its
    inner SVG markup. Returns an empty string if the file is missing so
    the renderer still produces a report (just without branding)."""
    asset = Path(__file__).resolve().parent / "primordecode_logo.svg"
    if not asset.exists():
        return ""
    raw = asset.read_text(encoding="utf-8")
    # Strip XML declaration + comments so the inline SVG embeds cleanly
    raw = re.sub(r"<\?xml[^?]*\?>\s*", "", raw)
    raw = re.sub(r"<!--.*?-->", "", raw, flags=re.DOTALL)
    return raw.strip()


# ----------------------------------------------------------------------
# Public entry point
# ----------------------------------------------------------------------

def make_html_report(
    run_dir: str | os.PathLike,
    *,
    output_name: str = "REPORT.html",
    agent: str | None = None,
) -> str:
    """Convert REPORT.md in *run_dir* to a self-contained REPORT.html.

    Returns the absolute path of the generated HTML file. Raises
    FileNotFoundError if REPORT.md is missing.

    The footer is branded "源境解码 · PrimorDecode 出品" + a meta
    line "Powered by OmicVerse · Generated by {agent}". `agent`
    resolves in this order:

      1. explicit kwarg
      2. summary.json["agent"] if present
      3. fallback to "OmicOS agent"

    Pipelines should write `summary.json["agent"] = "<agent_name>"`
    (e.g. "single_cell_preprocessor") so the report attributes
    itself correctly without the caller having to thread it through
    here.
    """
    run = Path(run_dir).resolve()
    md_path = run / "REPORT.md"
    if not md_path.exists():
        raise FileNotFoundError(f"REPORT.md not found in {run}")

    md_text = md_path.read_text(encoding="utf-8")
    body_html = _render_markdown(md_text)
    body_html = _inline_images(body_html, run)
    logo_svg = _load_logo()
    toc_html = _extract_toc(body_html, logo_svg=logo_svg)

    summary: dict = {}
    summary_path = run / "summary.json"
    if summary_path.exists():
        try:
            summary = json.loads(summary_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            summary = {}

    # title = first h1 in REPORT.md, fall back to dir name
    m = re.search(r'<h1 id="[^"]+">(.*?)</h1>', body_html, re.DOTALL)
    title = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else run.name

    # Splice summary cards INTO the body so the reader sees:
    # title → meta paragraph → stat strip → first section. Anchor: just
    # before the first <h2>, or at the end of body if there are no h2s.
    cards_html = _summary_cards(summary)
    if cards_html:
        h2_match = re.search(r"<h2 ", body_html)
        if h2_match:
            split = h2_match.start()
            body_html = body_html[:split] + cards_html + body_html[split:]
        else:
            body_html = body_html + cards_html

    # Resolve agent name for footer attribution. summary.json wins if
    # the calling pipeline populated it; otherwise the caller's explicit
    # kwarg wins; otherwise a generic fallback so we never emit
    # "Generated by None".
    agent_name = (agent or summary.get("agent") or "OmicOS agent").strip() or "OmicOS agent"

    html_out = _PAGE.format(
        title=html.escape(title),
        css=_CSS,
        toc=toc_html,
        body=body_html,
        logo=logo_svg,
        agent=html.escape(agent_name),
    )

    out_path = run / output_name
    out_path.write_text(html_out, encoding="utf-8")

    # Report missing images so the agent can fix them before the user sees gaps
    missing: list[str] = []
    for m in re.finditer(r'<img[^>]+src="([^"]+)"', body_html):
        src = m.group(1)
        if src.startswith(("data:", "http://", "https://")):
            continue
        if not (run / src).exists():
            missing.append(src)
    if missing:
        sys.stderr.write(
            "[report-html-generation] Warning: REPORT.md references "
            f"{len(missing)} image(s) that don't exist on disk: "
            f"{missing[:5]}{'…' if len(missing) > 5 else ''}\n"
        )

    return str(out_path)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("run_dir", help="outputs/<run_name>")
    p.add_argument("--name", default="REPORT.html")
    p.add_argument(
        "--agent",
        default=None,
        help=(
            "Agent name to embed in the footer (e.g. 'single_cell_preprocessor', "
            "'bulk_rna_analyst'). Falls back to summary.json[\"agent\"] then "
            "'OmicOS agent'."
        ),
    )
    args = p.parse_args()
    print(make_html_report(args.run_dir, output_name=args.name, agent=args.agent))
