#!/usr/bin/env python3
"""Planner — task decomposition for complex user queries.

Uses local Ollama LLM (deepseek-r1/gemma3) to decompose user input into
structured sub-tasks with dependencies. Injected into system prompt
so the LLM follows the plan during its tool-calling loop.
"""
from __future__ import annotations
import json
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError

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
         tools_available: list[str] | None = None,
         api_key: str = '', base_url: str = '', model: str = '') -> dict:
    """Decompose a user query into structured tasks.
    Uses the user's configured LLM; falls back to local Ollama if no api_key."""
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

    result = _call_llm(messages, api_key=api_key, base_url=base_url, model=model)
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


def _call_llm(messages: list[dict], api_key: str = '',
              base_url: str = '', model: str = '') -> str:
    """Call LLM for planning. Uses user's configured LLM if api_key provided,
    falls back to local Ollama."""
    if api_key and base_url:
        # Use user's configured LLM (OpenAI-compatible format)
        url = f"{base_url.rstrip('/')}/chat/completions"
        body = json.dumps({
            'model': model or 'deepseek-chat',
            'messages': messages,
            'temperature': 0.3,
            'max_tokens': 1024,
        }).encode()
        headers = {'Content-Type': 'application/json', 'Authorization': f'Bearer {api_key}'}
    else:
        # Fallback: local Ollama
        url = 'http://localhost:11434/api/chat'
        body = json.dumps({
            'model': 'deepseek-r1', 'messages': messages,
            'stream': False, 'options': {'temperature': 0.3, 'num_predict': 1024},
        }).encode()
        headers = {'Content-Type': 'application/json'}

    try:
        req = Request(url, data=body, headers=headers)
        with urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read())
        if 'choices' in data:
            # OpenAI format
            return data['choices'][0]['message']['content']
        # Ollama format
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
