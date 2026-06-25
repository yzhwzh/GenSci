#!/usr/bin/env bash
# compile.sh — concatenate per-section markdown + pandoc render.
#
# Usage:
#   ./compile.sh <project-dir> [format]
#
# format ∈ html (default) | pdf-quick | pdf-submission | latex | docx | standalone-html
#
# Project layout expected:
#   <project-dir>/
#     sections/01_title.md, 02_abstract.md, ...
#     references.bib
#     compiled/                  (output target — auto-created)
#     scripts/compile.sh         (this file, copied at project init)
#
# Section files are concatenated in lex-sort order — `01_*.md` comes
# before `02_*.md`. Inline TODO/FIXME/NOTE comments and HTML comments
# are stripped before pandoc.
#
# The script is self-contained — only standard pandoc and a few system
# tools (sed, perl, grep). Theme CSS is loaded from the calling skill's
# themes/ dir relative to this script (paper-rendering/themes/<name>.css).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SCRIPT_NAME="$(basename "$0")"

usage() {
  cat <<EOF
Usage: $SCRIPT_NAME <project-dir> [format]

  project-dir   Directory containing sections/, references.bib, etc.
  format        html (default), pdf-quick, pdf-submission, latex,
                docx, standalone-html

Environment:
  THEME         CSS theme name: academic_minimal (default) | academic_latex | <abs-path>.css
  LATEX_CLASS   Document class for pdf-submission/latex (default: article)

Examples:
  $SCRIPT_NAME ./papers/scrnaseq-degs                 # → HTML preview
  $SCRIPT_NAME ./papers/scrnaseq-degs pdf-quick       # → quick PDF
  THEME=academic_latex $SCRIPT_NAME . html
EOF
}

log()    { printf '[compile] %s\n' "$*"; }
warn()   { printf '[compile][WARN] %s\n' "$*" >&2; }
fail()   { printf '[compile][ERR ] %s\n' "$*" >&2; exit 1; }

[[ $# -lt 1 ]] && { usage; exit 1; }
[[ "${1:-}" == "-h" || "${1:-}" == "--help" ]] && { usage; exit 0; }

PROJECT_DIR="$(cd "$1" && pwd)"
FORMAT="${2:-html}"
THEME="${THEME:-academic_minimal}"
LATEX_CLASS="${LATEX_CLASS:-article}"

[[ -d "$PROJECT_DIR/sections" ]] || fail "no sections/ dir under $PROJECT_DIR"
mkdir -p "$PROJECT_DIR/compiled"

# ── 1. tool dependency check ──────────────────────────────────────────
need_tool() {
  command -v "$1" >/dev/null 2>&1 || fail "$1 not on PATH ($2)"
}
need_tool pandoc "install: conda install -c conda-forge pandoc"
case "$FORMAT" in
  pdf-quick)        need_tool weasyprint "install: pip install weasyprint" ;;
  pdf-submission)   command -v xelatex >/dev/null || command -v pdflatex >/dev/null || command -v tectonic >/dev/null \
                      || fail "no latex engine — install tectonic: cargo install tectonic" ;;
  standalone-html)  need_tool monolith "install: cargo install monolith" ;;
esac

# pandoc-crossref is required for @fig:/@tbl:/@eq: cross-refs to resolve
if ! command -v pandoc-crossref >/dev/null 2>&1; then
  warn "pandoc-crossref not found — cross-references like @fig:id will print literally"
  CROSSREF_FLAG=""
else
  CROSSREF_FLAG="--filter pandoc-crossref"
fi

# ── 2. find + concatenate sections ────────────────────────────────────
SECTION_FILES=()
while IFS= read -r f; do SECTION_FILES+=("$f"); done < <(
  find "$PROJECT_DIR/sections" -maxdepth 1 -type f -name '[0-9][0-9]_*.md' | sort
)
(( ${#SECTION_FILES[@]} > 0 )) || fail "no NN_*.md section files found in $PROJECT_DIR/sections/"

TS="$(date +%Y%m%d_%H%M%S)"
SLUG="$(basename "$PROJECT_DIR")"
TMP="$(mktemp)"
trap "rm -f '$TMP'" EXIT

log "concatenating ${#SECTION_FILES[@]} sections..."
for i in "${!SECTION_FILES[@]}"; do
  sf="${SECTION_FILES[$i]}"
  log "  + $(basename "$sf")"
  if (( i > 0 )); then
    # page break between sections — pandoc respects this for PDF/DOCX,
    # ignored for HTML
    printf '\n\n\\newpage\n\n' >> "$TMP"
  fi
  # strip HTML comments + lines starting with TODO/FIXME/NOTE/XXX
  perl -0777 -pe 's/<!--.*?-->//gs' "$sf" \
    | grep -vE '^[[:space:]]*(TODO|FIXME|NOTE|XXX|HACK):' \
    >> "$TMP"
done

# put a clean concatenated copy under compiled/ for inspection
CONCAT_MD="$PROJECT_DIR/compiled/${SLUG}_concat_${TS}.md"
cp "$TMP" "$CONCAT_MD"
log "wrote concatenated source: $CONCAT_MD"

# ── 3. resolve theme CSS ──────────────────────────────────────────────
if [[ "$THEME" == /* && -f "$THEME" ]]; then
  CSS_PATH="$THEME"
elif [[ -f "$SCRIPT_DIR/../themes/${THEME}.css" ]]; then
  CSS_PATH="$SCRIPT_DIR/../themes/${THEME}.css"
elif [[ -f "$PROJECT_DIR/themes/${THEME}.css" ]]; then
  CSS_PATH="$PROJECT_DIR/themes/${THEME}.css"
else
  warn "theme '$THEME' not found — falling back to no CSS"
  CSS_PATH=""
fi
[[ -n "$CSS_PATH" ]] && log "using theme: $CSS_PATH"

BIB="$PROJECT_DIR/references.bib"
[[ -f "$BIB" ]] || warn "references.bib not found — citations won't resolve"

PANDOC_COMMON_OPTS=(
  --from "markdown+yaml_metadata_block+citations+footnotes+tex_math_dollars+pipe_tables+fenced_divs+bracketed_spans"
  --standalone
  --toc
  --number-sections
  --citeproc
  ${BIB:+--bibliography "$BIB"}
  $CROSSREF_FLAG
  --resource-path "$PROJECT_DIR/sections:$PROJECT_DIR"
)

OUT_BASE="$PROJECT_DIR/compiled/${SLUG}_${TS}"

# ── 4. run pandoc per format ──────────────────────────────────────────
case "$FORMAT" in
  html)
    OUT="${OUT_BASE}.html"
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" \
      --to html5 --mathjax \
      ${CSS_PATH:+--css "$CSS_PATH"} \
      --metadata link-citations=true \
      -o "$OUT"
    ;;
  pdf-quick)
    HTML="${OUT_BASE}.html"
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" \
      --to html5 \
      ${CSS_PATH:+--css "$CSS_PATH"} \
      -o "$HTML"
    OUT="${OUT_BASE}.pdf"
    weasyprint "$HTML" "$OUT"
    ;;
  pdf-submission)
    OUT="${OUT_BASE}.pdf"
    ENGINE="xelatex"
    command -v xelatex >/dev/null || ENGINE="pdflatex"
    command -v "$ENGINE" >/dev/null || ENGINE="tectonic"
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" \
      --to pdf \
      --pdf-engine "$ENGINE" \
      -V "documentclass=$LATEX_CLASS" \
      -V "geometry:margin=1in" -V "fontsize=11pt" \
      -o "$OUT"
    ;;
  latex|tex)
    OUT="${OUT_BASE}.tex"
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" \
      --to latex \
      -V "documentclass=$LATEX_CLASS" \
      -V "geometry:margin=1in" -V "fontsize=11pt" \
      -o "$OUT"
    [[ -f "$BIB" ]] && cp "$BIB" "${OUT_BASE}.bib"
    ;;
  docx)
    OUT="${OUT_BASE}.docx"
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" \
      --to docx \
      ${PROJECT_DIR}/reference.docx +reference-doc="${PROJECT_DIR}/reference.docx" \
      -o "$OUT" 2>/dev/null || \
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" --to docx -o "$OUT"
    ;;
  standalone-html)
    HTML="${OUT_BASE}.html"
    pandoc "$TMP" "${PANDOC_COMMON_OPTS[@]}" \
      --to html5 --mathjax \
      ${CSS_PATH:+--css "$CSS_PATH"} \
      -o "$HTML"
    OUT="${OUT_BASE}_standalone.html"
    monolith "$HTML" -o "$OUT"
    ;;
  *)
    fail "unknown format: $FORMAT (use: html | pdf-quick | pdf-submission | latex | docx | standalone-html)"
    ;;
esac

# ── 5. verify output ──────────────────────────────────────────────────
[[ -f "$OUT" ]] || fail "pandoc produced no output: $OUT"
SIZE=$(stat -f%z "$OUT" 2>/dev/null || stat -c%s "$OUT" 2>/dev/null || echo 0)
(( SIZE > 1024 )) || warn "output suspiciously small: ${SIZE}B"

WC_W=$(wc -w < "$TMP" | tr -d ' ')
log "=== done ==="
log "format:     $FORMAT"
log "output:     $OUT  (${SIZE}B)"
log "word count: $WC_W"
log "sections:   ${#SECTION_FILES[@]}"
