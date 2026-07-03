#!/usr/bin/env python3
"""Generate Agent Architecture PPTX — 16:9 standard, all content fits page.
14 slides: title → overview (2 slides of 4) → 8 detail → GenSci → table → guide
"""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.shapes import MSO_SHAPE
import os

OUT = '/data/yuanwuzhou/102.ClaudeCode/06.GenSci/docs/svg/Agent_Architecture_Report.pptx'

# Colors
NAVY = RGBColor(0x1A, 0x1A, 0x2E)
ICE_BLUE = RGBColor(0xCA, 0xDC, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_BG = RGBColor(0xF0, 0xF2, 0xF8)
DARK = RGBColor(0x33, 0x33, 0x33)
GREY = RGBColor(0x88, 0x88, 0x88)
GREEN = RGBColor(0x00, 0x9E, 0x73)
ORANGE = RGBColor(0xE6, 0x9F, 0x00)
PINK = RGBColor(0xCC, 0x79, 0xA7)
BLUE = RGBColor(0x00, 0x72, 0xB2)
TEAL = RGBColor(0x56, 0xB4, 0xE9)
LV = RGBColor(0xE8, 0xEC, 0xF1)

C_ARCH = [BLUE, ORANGE, RGBColor(0x00,0x9E,0x73), PINK, TEAL, RGBColor(0xF0,0xE4,0x42), RGBColor(0x99,0x99,0x99), RGBColor(0x00,0x9E,0x73)]

ARCHES = [
    ('1', 'ReAct', '推理与行动协同', 'Thought → Action → Observation 循环',
     'OpenAI, Claude Tool Use, ReAct (Yao)', '简单通用，几乎所有场景都能套用', '需反复调大模型，成本高速度慢'),
    ('2', 'Plan-and-Execute', '规划与执行分离', 'Planner拆解 → Executor执行 → 回退重试',
     'BabyAGI, Plan-and-Solve, SWE-agent', '适合多步推理，可回滚', '规划质量取决于LLM'),
    ('3', 'Multi-Agent', '多智能体协作', '协调器 → [搜索/写作/编程/质检] → 汇总',
     'AutoGen, CrewAI, ChatDev', '专业分工明确，像真实团队', '协调成本高，可能冲突'),
    ('4', 'Reflective', '反思型智能体', '生成 → 反思 → 找错 → 修改 → 再检查',
     'Reflexion, Self-Critique', '输出质量极高，自我进化', '成本高，每轮调大模型'),
    ('5', 'Tool-Augmented', '工具增强型', '工具列表 → 自主选择 → 调用 → 整合',
     'MCP Protocol, OpenAI FC', '从"嘴炮"变"实干家"', '工具质量决定能力上限'),
    ('6', 'Memory-Augmented', '记忆增强型', '会话 → 短期 → 长期记忆(向量库)',
     'Mem0, LangGraph+Store', '适合持续交互和个性化', '记忆管理复杂'),
    ('7', 'RAG Agent', '检索增强生成', '查询 → 向量化 → 检索 → 排序 → LLM回答',
     'Self-RAG, Corrective RAG', '减少幻觉，可溯源', '检索质量决定回答质量'),
    ('8', 'Autonomous Loop', '自主智能体循环', '设目标 → 拆解 → 执行 → 评估 → 追踪',
     'Devin, Manus, AutoGPT', '高度自主，设置后可放手', '对系统稳定性要求极高'),
]

def tx(s, x, y, w, h, text, sz=14, color=DARK, bold=False, align=PP_ALIGN.LEFT):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    p = tf.paragraphs[0]; p.text = text; p.font.size = Pt(sz)
    p.font.color.rgb = color; p.font.bold = bold; p.font.name = 'Arial'; p.alignment = align

def rect(s, x, y, w, h, fill=None, line=None):
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill: sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line: sh.line.color.rgb = line; sh.line.width = Pt(1)
    else: sh.line.fill.background()
    return sh

def rrect(s, x, y, w, h, fill=None, line=None):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill: sh.fill.solid(); sh.fill.fore_color.rgb = fill
    if line: sh.line.color.rgb = line; sh.line.width = Pt(0.8)
    else: sh.line.fill.background()
    return sh

SW, SH = 10.0, 5.625  # 16:9 standard

prs = Presentation()
prs.slide_width = Inches(SW)
prs.slide_height = Inches(SH)

# ── Slide 1: Title ──
s = prs.slides.add_slide(prs.slide_layouts[6])
rect(s, 0, 0, SW, SH, fill=NAVY)
rect(s, 0, 2.6, SW, 0.04, fill=ICE_BLUE)
tx(s, 0.6, 1.5, 8.8, 0.9, 'AI Agent 八大主流架构总览', 36, WHITE, True, PP_ALIGN.CENTER)
tx(s, 0.6, 2.8, 8.8, 0.6, '2026 年业界最新实践总结', 16, ICE_BLUE, align=PP_ALIGN.CENTER)
tx(s, 0.6, 4.6, 8.8, 0.4, 'GenSci V4  ·  2026-07', 12, RGBColor(0x88,0x99,0xAA), align=PP_ALIGN.CENTER)

# ── Slide 2: Overview (8 cards, 4×2 grid) ──
s = prs.slides.add_slide(prs.slide_layouts[6])
rect(s, 0, 0, SW, SH, fill=LIGHT_BG)
tx(s, 0.4, 0.12, 9, 0.4, '主流架构一览', 22, NAVY, True)
rect(s, 0.4, 0.5, 1.4, 0.03, fill=BLUE)

for i, (num, en, cn, pipe, reps, pros, cons) in enumerate(ARCHES):
    c = C_ARCH[i]
    col, row = i % 4, i // 4
    cx, cy = 0.25 + col * 2.4, 0.65 + row * 2.4
    cw, ch = 2.25, 2.2

    rrect(s, cx, cy, cw, ch, fill=WHITE, line=RGBColor(0xDD,0xDD,0xDD))
    rect(s, cx, cy, cw, 0.04, fill=c)
    tx(s, cx+0.15, cy+0.1, cw-0.25, 0.22, f'{num}. {en}', 12, c, True)
    tx(s, cx+0.15, cy+0.32, cw-0.25, 0.18, cn, 8, GREY)
    tx(s, cx+0.15, cy+0.6, cw-0.25, 0.5, pipe, 8, DARK)
    tx(s, cx+0.15, cy+1.15, cw-0.25, 0.3, f'✓ {pros}', 8, GREEN)
    tx(s, cx+0.15, cy+1.45, cw-0.25, 0.3, f'✗ {cons}', 8, PINK)
    tx(s, cx+0.15, cy+1.75, cw-0.25, 0.3, reps, 7, GREY)

# ── Slides 4-11: Detail pages ──
for i, (num, en, cn, pipe, reps, pros, cons) in enumerate(ARCHES):
    s = prs.slides.add_slide(prs.slide_layouts[6])
    c = C_ARCH[i]
    rect(s, 0, 0, SW, SH, fill=LIGHT_BG)
    rect(s, 0, 0, 0.08, SH, fill=c)

    # Number circle
    badge = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.35), Inches(0.25), Inches(0.5), Inches(0.5))
    badge.fill.solid(); badge.fill.fore_color.rgb = c
    tx(s, 0.35, 0.28, 0.5, 0.44, num, 22, WHITE, True, PP_ALIGN.CENTER)

    tx(s, 1.0, 0.25, 8, 0.4, en, 28, c, True)
    tx(s, 1.0, 0.62, 8, 0.25, cn, 13, GREY)
    rect(s, 1.0, 0.92, 2.5, 0.02, fill=c)

    # Pipeline boxes
    steps = pipe.split(' → ')
    px, py = 0.35, 1.2
    for si, step in enumerate(steps):
        rrect(s, px, py, 1.5, 0.4, fill=WHITE, line=c)
        tx(s, px, py+0.06, 1.5, 0.28, step, 10, DARK, align=PP_ALIGN.CENTER)
        if si < len(steps)-1:
            tx(s, px+1.5, py+0.02, 0.3, 0.35, '→', 14, c, align=PP_ALIGN.CENTER)
        px += 1.8

    # Left: reps
    tx(s, 0.35, 1.9, 4.2, 0.25, '代表项目', 14, NAVY, True)
    tx(s, 0.35, 2.2, 4.2, 0.8, reps, 11, DARK)

    # Right: pros & cons cards
    tx(s, 5.0, 1.9, 4.5, 0.25, '优缺点', 14, NAVY, True)
    rrect(s, 5.0, 2.2, 4.5, 0.7, fill=WHITE, line=RGBColor(0xDD,0xDD,0xDD))
    rect(s, 5.0, 2.2, 0.05, 0.7, fill=GREEN)
    tx(s, 5.2, 2.25, 4.1, 0.6, f'✓  {pros}', 12, GREEN)

    rrect(s, 5.0, 3.1, 4.5, 0.7, fill=WHITE, line=RGBColor(0xDD,0xDD,0xDD))
    rect(s, 5.0, 3.1, 0.05, 0.7, fill=PINK)
    tx(s, 5.2, 3.15, 4.1, 0.6, f'✗  {cons}', 12, PINK)

    # Bottom note
    tx(s, 0.35, 4.5, 9, 0.8, '核心链路:  ' + pipe + '\n详细说明请参考 agent_architecture_analysis.md', 9, GREY)

# ── Slide 12: GenSci Architecture ──
s = prs.slides.add_slide(prs.slide_layouts[6])
rect(s, 0, 0, SW, SH, fill=LIGHT_BG)
tx(s, 0.4, 0.18, 9, 0.5, 'GenSci V4 — Agent 架构现状', 26, NAVY, True)
rect(s, 0.4, 0.62, 1.6, 0.03, fill=GREEN)

# Pipeline row 1
nodes1 = [('User Input', BLUE), ('Intent\nClassifier', ORANGE), ('Skill\nRetriever', ORANGE),
          ('Dynamic\nPrompt', GREEN), ('LLM\nOrch.', ORANGE)]
px = 0.25
for label, color in nodes1:
    rrect(s, px, 1.0, 1.15, 0.55, fill=WHITE, line=color)
    tx(s, px, 1.05, 1.15, 0.45, label, 8, DARK, align=PP_ALIGN.CENTER)
    tx(s, px+1.15, 1.12, 0.25, 0.4, '→', 14, BLUE, align=PP_ALIGN.CENTER)
    px += 1.4

# Row 2
nodes2 = [('Tool Executor\n(ThreadPool)', GREEN), ('Layered Memory\n(3-layer SQLite)', PINK), ('SSE Output', TEAL)]
px = 1.6
for label, color in nodes2:
    rrect(s, px, 1.9, 1.3, 0.55, fill=WHITE, line=color)
    tx(s, px, 1.95, 1.3, 0.45, label, 8, DARK, align=PP_ALIGN.CENTER)
    if px < 3.5:
        tx(s, px+1.3, 1.98, 0.25, 0.4, '→', 14, color, align=PP_ALIGN.CENTER)
    px += 1.6

# Architecture badges
tx(s, 0.4, 2.8, 9, 0.25, '架构类型', 12, NAVY, True)
badges = [('ReAct', BLUE), ('Memory-Aug.', PINK), ('Tool-Aug.', GREEN),
          ('Plan&Exec(partial)', ORANGE), ('RAG(partial)', TEAL)]
px = 0.4
for label, color in badges:
    rrect(s, px, 3.1, 1.3, 0.28, fill=color)
    tx(s, px, 3.13, 1.3, 0.22, label, 7, WHITE, True, PP_ALIGN.CENTER)
    px += 1.4

# Missing
tx(s, 0.4, 3.6, 9, 0.25, '△ 缺失组件', 12, PINK, True)
tx(s, 0.4, 3.9, 9, 0.8,
   'Planner (任务拆解)  |  Evaluator (质量评估)  |  Monitor (延迟/Token监控)  |  Auto-Retry (自动重试)  |  Human-in-the-Loop', 10, GREY)

# ── Slide 13: GenSci Assessment ──
s = prs.slides.add_slide(prs.slide_layouts[6])
rect(s, 0, 0, SW, SH, fill=LIGHT_BG)
tx(s, 0.4, 0.18, 9, 0.5, 'GenSci V4 — 现状评估', 26, NAVY, True)
rect(s, 0.4, 0.62, 1.6, 0.03, fill=ORANGE)

cols_data = [
    ('✅ 已有的', GREEN, [
        ('ReAct Loop', 'Tool-calling loop, max 5轮'),
        ('Intent Classifier', '10 intent, rule+TF-IDF'),
        ('Skill Retriever', 'TF-IDF, 22→Top-7, prompt 67→13KB'),
        ('Tool Execution', 'Parallel ThreadPool, ~8s'),
        ('Memory System', '3-layer SQLite'),
    ]),
    ('❌ 缺失/待改进', PINK, [
        ('Planner', '无独立规划器'),
        ('Evaluator', '无质量评估'),
        ('Monitor', '无指标采集'),
        ('Memory Format', '简单字符串，无重排序'),
    ]),
]
for ci, (title, color, items) in enumerate(cols_data):
    lx = 0.4 + ci * 5.0
    tx(s, lx, 0.9, 4.5, 0.3, title, 16, color, True)
    for i, (name, desc) in enumerate(items):
        y = 1.3 + i * 0.55
        rrect(s, lx, y, 4.5, 0.45, fill=WHITE, line=RGBColor(0xE0,0xE0,0xE0))
        rect(s, lx, y, 0.04, 0.45, fill=color)
        tx(s, lx+0.15, y+0.02, 4.1, 0.22, name, 11, DARK, True)
        tx(s, lx+0.15, y+0.24, 4.1, 0.2, desc, 8, GREY)

rrect(s, 0.4, 4.3, 9.2, 0.8, fill=WHITE, line=ORANGE)
rect(s, 0.4, 4.3, 9.2, 0.04, fill=ORANGE)
tx(s, 0.6, 4.45, 8.8, 0.5,
   '总线：已实现 ReAct + Tool-Augmented + Memory-Augmented 三大架构。缺少 Plan-and-Execute (Planner)、Reflective (Evaluator)、Autonomous Loop (Monitor)。链路完成度约 65%。',
   10, DARK)

# ── Slide 14: Comparison Table ──
s = prs.slides.add_slide(prs.slide_layouts[6])
rect(s, 0, 0, SW, SH, fill=LIGHT_BG)
tx(s, 0.4, 0.15, 9, 0.45, '关键设计维度对比', 24, NAVY, True)
rect(s, 0.4, 0.55, 1.6, 0.03, fill=BLUE)

arch_n = ['ReAct', 'P&E', 'M-Ag.', 'Refl.', 'Tool', 'Mem', 'RAG', 'Auto']
rows = [
    ['维度'] + arch_n,
    ['工具选择', '全量', '按任务', '按角色', '自身', '列表', '记忆', '检索', '自主'],
    ['执行方式', '串行', '按计划', '并行', '循环', '单步', '序列', '多轮', '无限'],
    ['持久记忆', '无', '任务', '按代理', '无', '无', '✅有', '知识库', '无'],
    ['显式规划', '隐式', '✅有', '协调', '无', '无', '无', '隐式', '✅有'],
    ['延迟', '高', '中', '很高', '中', '低', '中', '中', '高'],
    ['复杂度', '低', '中', '高', '中', '低', '中高', '中', '高'],
]
tbl = s.shapes.add_table(len(rows), len(rows[0]), Inches(0.3), Inches(0.7), Inches(9.4), Inches(4.5)).table
for ri, row in enumerate(tbl.rows):
    for ci, cell in enumerate(row.cells):
        cell.text = rows[ri][ci]
        for p in cell.text_frame.paragraphs:
            p.font.size = Pt(8); p.font.name = 'Arial'; p.alignment = PP_ALIGN.CENTER
            if ri == 0: p.font.bold = True; p.font.color.rgb = WHITE
            elif ci == 0: p.font.bold = True; p.font.color.rgb = NAVY
            else: p.font.color.rgb = DARK
        if ri == 0: cell.fill.solid(); cell.fill.fore_color.rgb = NAVY
        elif ci == 0: cell.fill.solid(); cell.fill.fore_color.rgb = LV
        elif '✅' in cell.text: cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor(0xE8,0xF5,0xE9)
        elif '❌' in cell.text: cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor(0xFD,0xE8,0xE8)

# ── Slide 15: Selection Guide ──
s = prs.slides.add_slide(prs.slide_layouts[6])
rect(s, 0, 0, SW, SH, fill=NAVY)
rect(s, 0, 2.7, SW, 0.04, fill=ICE_BLUE)
tx(s, 0.6, 0.8, 8.8, 0.6, '架构选型指南', 30, WHITE, True, PP_ALIGN.CENTER)

guide = [
    '简单任务、单步查询             →  ReAct / Tool-Augmented',
    '复杂、多步需要规划             →  Plan-and-Execute',
    '长期对话、需要个性化           →  Memory-Augmented',
    '不同角色、复杂流程             →  Multi-Agent',
    '质量敏感、需要精准             →  Reflective Agent',
    '减少幻觉、答案可溯源           →  RAG Agent',
    '长期自主任务、无人监督         →  Autonomous Loop',
    '领域工具、需要速度             →  GenSci Hybrid',
]
for i, item in enumerate(guide):
    tx(s, 1.2, 3.0 + i * 0.35, 7.6, 0.3, item, 13, WHITE)
tx(s, 0.6, 5.2, 8.8, 0.25, '工业级应用：多种架构组合使用', 9, RGBColor(0x88,0x99,0xAA), align=PP_ALIGN.CENTER)

prs.save(OUT)
print(f"PPTX: {OUT}  ({len(prs.slides)} slides)")
