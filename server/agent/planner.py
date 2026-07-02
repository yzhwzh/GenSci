#!/usr/bin/env python3
"""Planner — task decomposition for complex user queries.

Uses local Ollama LLM (phi4/gemma3) to decompose user input into
structured sub-tasks with dependencies. Injected into system prompt
so the LLM follows the plan during its tool-calling loop.
"""
from __future__ import annotations
import json
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError

OLLAMA_BASE = 'http://localhost:11434'
PLANNER_MODEL = 'phi4'  # 8.6GB. Fallback: gemma3:latest

PLANNER_SYSTEM_PROMPT = """You are a task planner for a biomedical data analysis agent.
Your job is to decompose the user's request into a structured plan.

Rules:
1. Break complex questions into 2-5 atomic sub-tasks
2. Each task must be doable with a SINGLE tool call
3. Set dependencies when one task needs another's results
4. Output ONLY valid JSON, no explanation

Available tools:
- web_search(query, mode): Search web ("literature" or "general")
- expression_plot(gene, ...): Gene expression analysis
- find_marker_genes(...): Find cell type markers
- differential_expression(...): DEG analysis
- get_data_summary(): Dataset summary (only when asked)
- statistical_analysis(...): Statistical tests
- find_related_genes(...): Co-expressed genes

Output format:
{"tasks": [{"id": 1, "tool": "tool_name", "params": {"key": "val"}, "depends_on": [], "purpose": "why this task"}], "reasoning": "one-line plan summary"}
"""


def plan(user_query: str, intent: str = '', context: str = '',
         tools_available: list[str] | None = None) -> dict:
    """Decompose a user query into structured tasks."""
    parts = [f'User request: {user_query}']
    if intent and intent != 'unknown':
        parts.append(f'Intent: {intent}')
    if tools_available:
        parts.append(f'Available tools: {", ".join(tools_available[:10])}')
    prompt_text = '\n'.join(parts)

    messages = [
        {'role': 'system', 'content': PLANNER_SYSTEM_PROMPT},
        {'role': 'user', 'content': prompt_text},
    ]

    result = _call_llm(messages)
    if not result:
        return {'tasks': [], 'reasoning': 'Planner unavailable'}

    try:
        plan_data = _parse_json(result)
        return {'tasks': plan_data.get('tasks', []),
                'reasoning': plan_data.get('reasoning', '')}
    except (json.JSONDecodeError, ValueError) as e:
        return {'tasks': [], 'reasoning': f'Parse failed: {e}'}


def format_plan_for_prompt(plan: dict) -> str:
    """Format a plan as a prompt section."""
    tasks = plan.get('tasks', [])
    reasoning = plan.get('reasoning', '')
    if not tasks:
        return ''

    parts = ['\n\n=== Execution Plan ===']
    if reasoning:
        parts.append(f'Plan: {reasoning}')
    for t in tasks:
        deps = t.get('depends_on', [])
        dep_str = f' [after step {deps}]' if deps else ''
        params = t.get('params', {})
        ps = ', '.join(f'{k}={v}' for k, v in params.items())
        parts.append(f'  Step {t["id"]}: {t["tool"]}({ps}){dep_str}')
        if t.get('purpose'):
            parts.append(f'    Purpose: {t["purpose"]}')
    parts.append('\nFollow this plan. Complete all steps before final answer.')
    return '\n'.join(parts)


def _call_llm(messages: list[dict]) -> str:
    url = f'{OLLAMA_BASE}/api/chat'
    body = json.dumps({
        'model': PLANNER_MODEL, 'messages': messages,
        'stream': False, 'options': {'temperature': 0.3, 'num_predict': 1024},
    }).encode()
    try:
        req = Request(url, data=body, headers={'Content-Type': 'application/json'})
        with urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
        return data.get('message', {}).get('content', '')
    except (URLError, json.JSONDecodeError) as e:
        print(f'[planner] Error: {e}')
        return ''


def _parse_json(text: str) -> dict:
    text = text.strip()
    # Strip markdown code fences
    if text.startswith('```'):
        start = text.find('{')
        text = text[start:] if start >= 0 else text
        end = text.rfind('}')
        text = text[:end + 1] if end >= 0 else text
    text = text.removeprefix('```json').removesuffix('```').strip()
    return json.loads(text)
