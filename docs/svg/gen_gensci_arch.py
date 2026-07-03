#!/usr/bin/env python3
"""Generate GenSci Architecture SVG — current pipeline with gaps marked.
Shows what's implemented (solid) and what's missing (dashed/red).
"""
import subprocess, os

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
# Okabe-Ito
BLUE, ORANGE, GREEN = '#0072B2', '#E69F00', '#009E73'
PINK, SKYBLUE, GREY = '#CC79A7', '#56B4E9', '#999999'
RED = '#D55E00'
BLUE_L, ORANGE_L = '#D6E8F7', '#FCE5C8'
GREEN_L, PINK_L = '#C8E6D3', '#F0D5E4'
SKYBLUE_L = '#D4EEF7'
RED_L = '#FADBD8'


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def build_svg():
    W, H = 820, 620
    cx = W // 2

    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" height="100%">',
        f'<rect width="100%" height="100%" fill="#FAFBFE"/>',
        # Title
        f'<text x="{cx}" y="28" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="15" font-weight="bold" fill="#1a1a2e">GenSci V4 Agent Architecture</text>',
        f'<text x="{cx}" y="44" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="9" fill="#888">ReAct + Memory-Augmented Hybrid  |  Dashed = Missing Components</text>',
    ]

    # Arrow defs
    lines.append('<defs>')
    lines.append(f'<marker id="arr_dn" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 Z" fill="{BLUE}"/></marker>')
    lines.append(f'<marker id="arr_rt" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 Z" fill="{BLUE}"/></marker>')
    lines.append(f'<marker id="arr_rd" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L10,5 L0,10 Z" fill="{RED}"/></marker>')
    lines.append('</defs>')

    def mkbox(x, y, w, h, fill, stroke, label='', fs=9, bold=False, color='#333', dash=None, radius=6):
        da = f' stroke-dasharray="{dash}"' if dash else ''
        lines.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" ry="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.5"{da}/>')
        if label:
            fw = 'font-weight="bold"' if bold else ''
            lines.append(f'<text x="{x+w//2}" y="{y+h//2+3}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="{fs}" fill="{color}" {fw}>{esc(label)}</text>')

    def mkarr(x1, y1, x2, y2, color=BLUE, dash=None, label=''):
        da = f' stroke-dasharray="{dash}"' if dash else ''
        mid_y = (y1 + y2) // 2 - 10
        lx = (x1 + x2) // 2
        lines.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.5" marker-end="url(#arr_dn)"{da}/>')
        if label:
            lines.append(f'<text x="{lx}" y="{mid_y}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="7" fill="{color}">{esc(label)}</text>')

    def mkarr_rt(x1, y1, x2, y2, color=BLUE, label=''):
        mid_y = (y1 + y2) // 2
        mid_x = (x1 + x2) // 2
        lines.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.5" marker-end="url(#arr_rt)"/>')
        if label:
            lines.append(f'<text x="{mid_x}" y="{mid_y-8}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="7" fill="{color}">{esc(label)}</text>')

    # ═══ LEFT: Current Pipeline ═══
    col_w, row_h = 110, 42
    gap = 12
    lx, ly = 20, 62

    row1 = [('User Input', BLUE), ('Intent\nClassifier', ORANGE), ('Skill\nRetriever', ORANGE),
            ('Dynamic\nPrompt', GREEN), ('LLM\nOrchestrator', ORANGE)]
    row2 = [('Tool Executor\n(ThreadPool)', GREEN), ('Layered Memory\n(3-layer SQLite)', PINK)]

    px = lx
    for label, color in row1:
        mkbox(px, ly, col_w, row_h, 'white', color, label, fs=7.5 if '\n' in label else 9, bold=True)
        mkarr_rt(px+col_w, ly+row_h//2, px+col_w+gap, ly+row_h//2, color)
        px += col_w + gap

    r2y = ly + row_h + 40
    tlx = lx
    mkbox(tlx, r2y, col_w, row_h, 'white', GREEN, row2[0][0], fs=7.5, bold=True)
    mkarr_rt(tlx+col_w, r2y+row_h//2, tlx+col_w+gap, r2y+row_h//2, GREEN)
    mkbox(tlx+col_w+gap, r2y, col_w, row_h, 'white', PINK, row2[1][0], fs=7.5, bold=True)

    # SQLite below memory
    mkbox(tlx+col_w+gap, r2y+row_h+12, col_w, 26, PINK_L, PINK, 'SQLite', fs=7.5, color=PINK)

    # Output
    ox = tlx + (col_w+gap) * 2 + 5
    oy = r2y + (row_h-26)//2
    mkbox(ox, oy, 90, 26, SKYBLUE_L, SKYBLUE, 'Output\n(SSE Stream)', fs=7, bold=True, color=SKYBLUE)
    mkarr_rt(tlx+col_w+gap+col_w, r2y+row_h//2, ox, oy+13, SKYBLUE)

    # Vertical: LLM -> Tool
    mkarr(lx+(col_w+gap)*3+col_w//2, ly+row_h, tlx+col_w//2, r2y, BLUE, label='tool_call')

    # Memory feedback to prompt
    mkarr(tlx+col_w+gap+col_w//2, r2y, lx+(col_w+gap)*2+col_w//2, ly+row_h, PINK, label='past facts', dash='5,3')

    # ═══ RIGHT: Missing ═══
    rx, ry2 = 495, 62
    lines.append(f'<text x="{rx+65}" y="{ry2-5}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="11" font-weight="bold" fill="{RED}">Missing Components</text>')

    missing = [
        ('Planner (Task Decomposition)', 'Auto-split query into sub-tasks'),
        ('Evaluator (Quality Gate)', 'Judge if results meet requirements'),
        ('Monitor (Metrics)', 'Latency, token count, success rate'),
        ('Auto-Retry / Fallback', 'Re-plan on failure instead of crash'),
        ('Human-in-the-Loop', 'Request approval on critical steps'),
    ]
    my = ry2 + 5
    for ml, md in missing:
        mkbox(rx, my, 145, rrow_h := 40, RED_L, RED, ml, fs=7, bold=True, color=RED, radius=6, dash='4,3')
        lines.append(f'<text x="{rx+152}" y="{my+rrow_h//2+3}" font-family="Helvetica,Arial,sans-serif" font-size="6.5" fill="#555">{esc(md)}</text>')
        my += rrow_h + 12

    # ═══ BOTTOM Assessment ═══
    by = 420
    lines.append(f'<rect x="20" y="{by}" width="780" height="185" rx="8" ry="8" fill="white" stroke="#ddd" stroke-width="1"/>')
    lines.append(f'<text x="{cx}" y="{by+18}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="10" font-weight="bold" fill="#333">Current State Assessment</text>')

    cols = [
        ('Has', [
            ('ReAct Loop', 'Complete: classify → retrieve → prompt → LLM → tool → memory', GREEN),
            ('Intent Classifier', '10 intents, rule+TF-IDF, zero LLM cost', GREEN),
            ('Skill Retriever', 'TF-IDF, 22→Top-7, prompt 67KB→13KB', GREEN),
            ('Tool Execution', 'Parallel ThreadPool, ~8s multi-tool', GREEN),
            ('Memory System', '3-layer SQLite (Procedural+Working+Entity)', GREEN),
        ]),
        ('Missing / Needs Work', [
            ('Planner', 'No independent planner. Relies on LLM autonomy, no guarantee', RED),
            ('Evaluator', 'No evaluation. Result quality depends entirely on LLM', RED),
            ('Memory Formatting', 'Simple f-string, no re-ranking or filtering', ORANGE),
            ('Task Decomposition', 'Depends on system prompt hints, not structured', RED),
        ]),
    ]

    cx1, cx2 = 30, 410
    for ci, (title, items) in enumerate(cols):
        sx = cx1 if ci == 0 else cx2
        y = by + 30
        lines.append(f'<text x="{sx}" y="{y}" font-family="Helvetica,Arial,sans-serif" font-size="8.5" font-weight="bold" fill="#333">{esc(title)}</text>')
        y += 18
        for name, desc, c in items:
            icon = '✅' if c == GREEN else ('❌' if c == RED else '⚠️')
            lines.append(f'<text x="{sx+5}" y="{y}" font-family="Helvetica,Arial,sans-serif" font-size="7.5" fill="#444">{icon} <tspan font-weight="bold">{esc(name)}</tspan>  {esc(desc)}</text>')
            y += 16

    lines.append('</svg>')
    return '\n'.join(lines)


def main():
    svg_path = os.path.join(OUT_DIR, 'gensci_architecture.svg')
    png_path = svg_path.replace('.svg', '.png')

    content = build_svg()
    with open(svg_path, 'w') as f:
        f.write(content)
    print(f"SVG: {svg_path}  ({len(content):,} bytes)")

    for tool, args in [
        ('rsvg-convert', ['rsvg-convert', svg_path, '-o', png_path]),
        ('cairosvg', ['python3', '-m', 'cairosvg', svg_path, '-o', png_path]),
    ]:
        try:
            subprocess.run(args, check=True, capture_output=True, timeout=30)
            print(f"PNG: {png_path}  ({os.path.getsize(png_path):,} bytes)")
            return
        except:
            continue
    print("PNG: install cairosvg")


if __name__ == '__main__':
    main()
