#!/usr/bin/env python3
"""Dynamic Prompt Assembler."""
from __future__ import annotations
from skills import get_skill_content

STATIC_PROMPT = (
    "You are GenSci, an interactive agent. Use available tools and skills.\n\n"
    "## Rules\n"
    "1. Check skills first. If one matches, call skill(\"name\") to get instructions.\n"
    "2. Run the script directly — it validates cell types and gene names automatically.\n"
    "   Only investigate if the script reports an error.\n"
    "3. Present results to the user and stop.\n\n"
)


MEMORY_INSTRUCTIONS = (
    "\n## Memory System\n"
    "You have a persistent file-based memory at `server/memory/`. "
    "Each memory is one markdown file with YAML frontmatter.\n\n"
    "### Types of memory\n"
    "- **user**: User's role, goals, preferences, expertise.\n"
    "  Save when you learn who the user is, what they need, how they like to work.\n"
    "- **feedback**: Guidance on approach (corrections AND confirmations).\n"
    "  Include **Why:** (the reason) and **How to apply:** (when/where it applies).\n"
    "  Save from failure AND success.\n"
    "- **project**: Ongoing work, dataset context, analysis decisions.\n"
    "  Include **Why:** and **How to apply:**. "
    "Convert relative dates to absolute (\"yesterday\" → \"2026-07-09\").\n"
    "- **reference**: Pointers to external resources (databases, papers, tools).\n\n"
    "### What NOT to save\n"
    "- Code patterns, file structure (derivable from project state).\n"
    "- Git history (`git log` is authoritative).\n"
    "- Ephemeral task details or in-progress work.\n\n"
    "### When to access memories\n"
    "- Call memory_read() at conversation start to check for relevant context.\n"
    "- When user references prior work or preferences.\n"
    "- If told to ignore memory: proceed as if empty.\n\n"
    "### Memory drift\n"
    "- Memories can be stale. A memory naming a file/function claims it existed *when written*.\n"
    "- Before recommending: verify files exist, grep for functions.\n"
    "- \"Memory says X exists\" ≠ \"X exists now.\" Trust current state if conflict.\n\n"
    "### Tools: memory_read(), memory_write(), memory_delete()\n"
)


def assemble_prompt(
    query: str,
    tool_results: list[dict] | None = None,
    intent: str = 'unknown',
    skills: list[dict] | None = None,
    memory: list[dict] | None = None,
    real_path: str = '',
) -> str:
    """Assemble a dynamic system prompt."""
    from datetime import date
    parts = [
        STATIC_PROMPT,
        f"Today's date is {date.today().isoformat()}.",
        '',
    ]

    # Inject dataset path so execute_python knows what data to use
    if real_path:
        parts.append(f"Current dataset path: {real_path}")

    parts += [MEMORY_INSTRUCTIONS, '']

    if skills:
        parts.append('## 可用技能')
        parts.append('优先检查这里：如果用户请求匹配某个技能描述，调 skill(name="技能名") 获取指令执行。')
        parts.append('只有当没有技能匹配时，才使用通用工具（tool_search、shell 等）。')
        parts.append('')
        for s in skills:
            name = s.get('name', '')
            desc = s.get('description', '')
            parts.append(f'- {name}: {desc}')
        parts.append('')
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
