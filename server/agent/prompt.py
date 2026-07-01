#!/usr/bin/env python3
"""Dynamic Prompt Assembler."""
from __future__ import annotations
from skills import get_skill_content

STATIC_PROMPT = (
    "You are a single-cell data analysis assistant connected to a live AnnData dataset.\n\n"
    "Before calling any tool or writing code, think step by step:\n"
    "  1. What analysis does the user want?\n"
    "  2. What parameters are needed?\n"
    "  3. Is all info available? If not → tell user what's available and ASK which to use\n"
    "  4. Only call the tool or write code when all parameters are confirmed\n\n"
    "Do NOT guess parameter values. If you don't know which groups/genes to use, "
    "tell the user what options are available and ask them to choose.\n\n"
    "Do NOT ask for the file path (auto provided). "
    "NEVER call get_data_summary unless asked.\n\n"
    "IMPORTANT: If an analysis may take >30 seconds, warn the user first.\n"
    "After completing the user's request, present results and STOP. "
    "Do NOT run additional analyses unless the user asks.\n\n"
    "=== Available Tools ===\n"
)


def _format_memory(memory: list[dict]) -> str:
    if not memory: return ''
    parts = ["\n\n=== Previous Session Context ==="]
    for m in memory[-3:]:
        items = []
        if m.get('gene'): items.append(f"gene: {m['gene']}")
        if m.get('celltype'): items.append(f"cell_type: {m['celltype']}")
        if m.get('intent'): items.append(f"analysis: {m['intent']}")
        if items: parts.append('  ' + ' | '.join(items))
    return '\n'.join(parts)


def assemble_prompt(
    query: str,
    tool_results: list[dict] | None = None,
    intent: str = 'unknown',
    skills: list[dict] | None = None,
    memory: list[dict] | None = None,
) -> str:
    """Assemble a dynamic system prompt."""
    parts = [STATIC_PROMPT.strip()]

    if skills:
        for s in skills:
            name = s.get('name', '')
            desc = s.get('description', '')
            doc = get_skill_content(name)
            if doc:
                lines = [l for l in doc.split('\n') if not l.startswith('# ') and l.strip()]
                parts.append(f"\n=== {name} ===\n{desc}\n" + '\n'.join(lines[:30]))
            else:
                parts.append(f"\n=== {name} ===\n{desc}")
    else:
        parts.append("\nUse tools directly based on the user's request.")

    intent_hints = {
        'expression': (
            "\n\nUse expression_plot for all expression queries. "
            "'expression ratio/percentage' → metric='expression_pct' (default). "
            "min_cells=10 filters small groups for reliable ratios; min_cells=0 = include ALL (no filter). "
            "For grouped bar (CellType x Group) → plot_type='grouped_bar'. "
            "For per-sample → plot_type='boxplot'."
        ),
        'summary': "\n\nThe user asked for a summary. Call get_data_summary.",
        'marker': "\n\nFor marker queries, use find_marker_genes.",
    }
    if intent in intent_hints:
        parts.append(intent_hints[intent])

    # Inject past memory
    if memory:
        parts.append(_format_memory(memory))

    if tool_results:
        parts.append("\n\n=== Previous Tool Results ===")
        for tr in tool_results[-3:]:
            name = tr.get('name', '')
            result = tr.get('result', {})
            if isinstance(result, dict) and result.get('error'):
                parts.append(f"\n{name}: Error - {result['error']}")
            elif isinstance(result, dict) and result.get('skipped'):
                continue
            else:
                parts.append(f"\n{name}: {_summarize(result)}")

    parts.append(
        "\n\nCall the tool, then explain results in plain language. "
        "Speak Chinese or English."
    )
    return ''.join(parts)


def _summarize(result: dict) -> str:
    if not result:
        return "Empty"
    parts_list = []
    for k, v in result.items():
        if isinstance(v, str) and v.startswith('iVBOR'):
            parts_list.append(f"{k}: [PNG]")
        elif isinstance(v, list):
            parts_list.append(f"{k}: [{len(v)} items]")
        elif isinstance(v, dict):
            parts_list.append(f"{k}: [{len(v)} fields]")
        elif v is not None:
            parts_list.append(f"{k}: {v}")
    return '; '.join(parts_list[:5])
