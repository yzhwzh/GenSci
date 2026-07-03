#!/usr/bin/env python3
"""Generate PPT-friendly 8-Agent-Architecture SVG (Chinese).
2 columns × 4 rows layout, fits 16:9 widescreen.
"""
import subprocess, os, re

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

# Okabe-Ito palette
BLUE, ORANGE, GREEN, PINK = '#0072B2', '#E69F00', '#009E73', '#CC79A7'
SKYBLUE, YELLOW, GREY = '#56B4E9', '#F0E442', '#999999'
BLUE_L, ORANGE_L = '#D6E8F7', '#FCE5C8'
GREEN_L, PINK_L = '#C8E6D3', '#F0D5E4'
SKYBLUE_L, YELLOW_L = '#D4EEF7', '#FDF6D0'
GREY_L = '#E8E8E8'

# 8 architectures from the user's text
ARCHES = [
    ('1', 'ReAct', '推理与行动协同',
     '思考 → 行动 → 观察 → 循环',
     '最基础的架构，所有高级架构的起点。Agent 先推理（Thought），再行动（Action，如调API），然后观察反馈（Observation），直到任务完成',
     '简单通用，几乎所有场景都能套用',
     '需反复调大模型，成本高速度慢',
     BLUE, BLUE_L),

    ('2', 'Plan-and-Execute', '规划与执行分离',
     '规划器 → 子任务列表 → 执行器逐个执行 → 回退重试',
     '规划器将复杂目标拆解为有序子任务，执行器严格按计划执行，遇问题回退重试',
     '适合多步推理复杂任务，可回滚',
     '规划不一定准确，简单任务显笨重',
     ORANGE, ORANGE_L),

    ('3', 'Multi-Agent', '多智能体协作',
     '协调器 → [搜索, 写作, 编程, 质检] → 汇总',
     '多个专业 Agent 协作，协调器分发任务，专家 Agent 各司其职，共享知识库汇总结果',
     '专业分工明确，像真实团队运作',
     '协调成本高，Agent 间可能冲突',
     GREEN, GREEN_L),

    ('4', 'Reflective Agent', '反思型智能体',
     '生成 → 反思 → 找错 → 修改 → 再检查 → 达标输出',
     '自我优化架构。生成初稿后进入"生成→反思→找错→修改→再检查"循环，迭代 3-5 轮',
     '输出质量极高，具备自我进化能力',
     '成本高昂，每轮都调大模型',
     PINK, PINK_L),

    ('5', 'Tool-Augmented', '工具增强型',
     '请求 → 自主选择工具 → 调用(搜索/分析/发邮件) → 整合回复',
     '给大模型装上手和脚，维护工具列表，自主决定调哪个工具，将结果整合后回复',
     '让 Agent 从"嘴炮"变"实干家"',
     '工具本身质量决定 Agent 能力上限',
     SKYBLUE, SKYBLUE_L),

    ('6', 'Memory-Augmented', '记忆增强型',
     '四级记忆: 会话上下文 → 短期记忆 → 长期记忆(向量库) → 知识库',
     '构建四级记忆体系，使 Agent 在多轮长期交互中不会"失忆"',
     '适合需持续交互和个性化服务的场景',
     '记忆管理复杂，存储随时间增长',
     YELLOW, YELLOW_L),

    ('7', 'RAG Agent', '检索增强生成',
     '查询 → 向量化 → 检索知识库 → 排序 → 拼入上下文 → LLM 生成答案',
     '先查资料再回答。有效减少模型幻觉，回答可溯源',
     '减少幻觉，可溯源，知识库实时更新',
     '检索质量决定回答质量，需维护知识库',
     GREY, GREY_L),

    ('8', 'Autonomous Loop', '自主智能体循环',
     '设目标 → 拆解 → 排优先级 → 执行 → 评估 → 记录 → 追踪 → 下一任务',
     '自动化最高的架构。设目标后自动进入无限循环，直到目标达成',
     '高度自主，设置后可放手',
     '对模型推理能力和系统稳定性要求极高',
     GREEN, '#A8DDB5'),
]

COL_W = 410
ROW_H = 128
TITLE_H = 50
LEGEND_H = 28
GAP = 6
COL_GAP = 14
MARGIN_X = 14
MARGIN_Y = 8

TOTAL_W = MARGIN_X * 2 + COL_W * 2 + COL_GAP + 20
TOTAL_H = TITLE_H + 4 * (ROW_H + GAP) + LEGEND_H + MARGIN_Y * 2 + 10


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def build_svg():
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {TOTAL_W} {TOTAL_H}" width="100%" height="100%">',
        f'<rect width="100%" height="100%" fill="white"/>',
        # Subtle background gradient
        f'<defs>',
        f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#FAFBFE"/><stop offset="100%" stop-color="#F5F7FB"/></linearGradient>',
        f'</defs>',
        f'<rect width="100%" height="100%" fill="url(#bg)"/>',

        # Title
        f'<text x="{TOTAL_W//2}" y="{TITLE_H-14}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="14" font-weight="bold" fill="#1a1a2e">AI Agent 八大主流架构总览（2026）</text>',
    ]

    # Arrow marker defs
    lines.append('<defs>')
    for c in set(a[6] for a in ARCHES):
        lid = f'arr_{c.strip("#")}'
        lines.append(f'<marker id="{lid}" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="{c}"/></marker>')
    # Legend dot marker
    lines.append(f'<marker id="arr_base" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="4" markerHeight="4" orient="auto"><path d="M0,0 L8,4 L0,8 Z" fill="#999"/></marker>')
    lines.append('</defs>')

    def draw_arrow(x1, y1, x2, y2, color):
        lid = f'arr_{color.strip("#")}'
        lines.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.2" marker-end="url(#{lid})"/>')

    def draw_pipeline(ox, oy, steps, color):
        box_w = 70
        box_h = 22
        arrow_gap = 4
        px = ox
        max_steps = 6
        steps = steps[:max_steps]
        for si, step in enumerate(steps):
            lines.append(f'<rect x="{px}" y="{oy}" width="{box_w}" height="{box_h}" rx="4" ry="4" fill="white" stroke="{color}" stroke-width="1.1"/>')
            fs = 6.5 if len(step) > 6 else 7
            lines.append(f'<text x="{px+box_w//2}" y="{oy+box_h//2+2}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="{fs}" fill="#333">{esc(step)}</text>')
            if si < len(steps) - 1:
                ax = px + box_w
                ay = oy + box_h // 2
                draw_arrow(ax, ay, ax + arrow_gap, ay, color)
            px += box_w + arrow_gap

    for i, (num, name_en, name_cn, pipeline, desc, pros, cons, color, color_light) in enumerate(ARCHES):
        col = i % 2
        row = i // 2

        ox = MARGIN_X + col * (COL_W + COL_GAP)
        oy = TITLE_H + row * (ROW_H + GAP)

        # Background card
        lines.append(f'<rect x="{ox}" y="{oy}" width="{COL_W}" height="{ROW_H+2}" rx="8" ry="8" fill="{color_light}" opacity="0.30" stroke="{color}" stroke-width="0.8"/>')

        # Number badge
        lines.append(f'<circle cx="{ox+16}" cy="{oy+14}" r="10" fill="{color}"/>')
        lines.append(f'<text x="{ox+16}" y="{oy+17.5}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="8.5" font-weight="bold" fill="white">{num}</text>')

        # Name (English + Chinese)
        lines.append(f'<text x="{ox+32}" y="{oy+13}" font-family="Helvetica,Arial,sans-serif" font-size="9" font-weight="bold" fill="{color}">{esc(name_en)}</text>')
        lines.append(f'<text x="{ox+32}" y="{oy+25}" font-family="Helvetica,Arial,sans-serif" font-size="7" fill="#555">{esc(name_cn)}</text>')

        # Pipeline (compact, single horizontal line)
        steps = [s.strip() for s in pipeline.split(' → ')]
        draw_pipeline(ox + 6, oy + 34, steps, color)

        # Description (one line, truncated)
        desc_short = desc if len(desc) <= 58 else desc[:56] + '…'
        lines.append(f'<text x="{ox+6}" y="{oy+76}" font-family="Helvetica,Arial,sans-serif" font-size="6.5" fill="#555">{esc(desc_short)}</text>')

        # Tags: pros + cons
        tag_y = oy + 96
        # Pros tag
        lines.append(f'<rect x="{ox+6}" y="{tag_y-5}" width="42" height="16" rx="8" fill="{GREEN}" opacity="0.8"/>')
        lines.append(f'<text x="{ox+27}" y="{tag_y+4}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="6.5" font-weight="bold" fill="white">优点</text>')
        lines.append(f'<text x="{ox+54}" y="{tag_y+4}" font-family="Helvetica,Arial,sans-serif" font-size="6.5" fill="#444">{esc(pros)}</text>')

        # Cons tag
        cx = ox + COL_W // 2 + 10
        lines.append(f'<rect x="{cx}" y="{tag_y-5}" width="42" height="16" rx="8" fill="{PINK}" opacity="0.8"/>')
        lines.append(f'<text x="{cx+21}" y="{tag_y+4}" text-anchor="middle" font-family="Helvetica,Arial,sans-serif" font-size="6.5" font-weight="bold" fill="white">缺点</text>')
        lines.append(f'<text x="{cx+48}" y="{tag_y+4}" font-family="Helvetica,Arial,sans-serif" font-size="6.5" fill="#444">{esc(cons)}</text>')

    # Legend
    ly = TOTAL_H - LEGEND_H - 8
    lines.append(f'<line x1="{MARGIN_X}" y1="{ly-2}" x2="{TOTAL_W-MARGIN_X}" y2="{ly-2}" stroke="#ddd" stroke-width="0.8"/>')
    legend_items = [
        '方框=流程步骤　→',
        '蓝=交互层',
        '橙=推理层',
        '绿=工具/执行层',
        '粉=优化层',
    ]
    lx = MARGIN_X + 8
    for li in legend_items:
        lines.append(f'<text x="{lx}" y="{ly+14}" font-family="Helvetica,Arial,sans-serif" font-size="6.5" fill="#888">{esc(li)}</text>')
        lx += 165

    lines.append('</svg>')
    return '\n'.join(lines)


def main():
    svg_path = os.path.join(OUT_DIR, 'agent_8_architectures_cn.svg')
    png_path = svg_path.replace('.svg', '.png')

    svg_content = build_svg()
    with open(svg_path, 'w') as f:
        f.write(svg_content)
    print(f"SVG: {svg_path}  ({len(svg_content):,} bytes)")

    vb = re.search(r'viewBox="([^"]+)"', svg_content)
    if vb:
        parts = vb.group(1).split()
        w, h = int(parts[2]), int(parts[3])
        print(f"尺寸: {w}×{h}  =  {w/72:.1f}×{h/72:.1f}in  16:9比={w/h:.2f}")

    # Convert to PNG
    for cmd, args in [
        ('rsvg-convert', ['rsvg-convert', svg_path, '-o', png_path]),
        ('cairosvg', ['python3', '-m', 'cairosvg', svg_path, '-o', png_path]),
    ]:
        try:
            subprocess.run(args, check=True, capture_output=True, timeout=30)
            sz = os.path.getsize(png_path)
            print(f"PNG: {png_path}  ({sz:,} bytes)")
            return
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
    # Fallback: try Graphviz' dot for PNG conversion via inkscape
    try:
        subprocess.run(['inkscape', svg_path, '-o', png_path], check=True, capture_output=True, timeout=30)
        print(f"PNG: {png_path}  ({os.path.getsize(png_path):,} bytes)")
    except:
        print("PNG: install cairosvg (pip install cairosvg) or Inkscape for conversion")


if __name__ == '__main__':
    main()
