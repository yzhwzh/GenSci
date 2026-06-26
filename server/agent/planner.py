"""Task Planner — decomposes complex queries into sub-tasks."""
from __future__ import annotations
import re
from .intent import classify


def plan_tasks(query: str) -> list[dict]:
    """Decompose a user query into sub-tasks. Each task: {query, intent, gene, celltype, depends_on}."""
    parts = _split_query(query)
    tasks = []
    for i, part in enumerate(parts):
        if not part.strip(): continue
        r = classify(part)
        task = {'query': part.strip(), 'intent': r['intent'],
                'gene': r.get('gene'), 'celltype': r.get('celltype')}
        if i > 0: task['depends_on'] = list(range(i))
        tasks.append(task)
    return tasks


def _split_query(query: str) -> list[str]:
    separators = [
        r',\s*then\s+', r'\.\s*then\s+', r'\bthen\s+',
        r',\s*after\s+that', r'\.\s*after\s+that',
        r'\band\s+then\s+', r'\bnext\s*[:,]\s*', r'\balso\s+',
    ]
    parts = [query]
    for sep in separators:
        new_parts = []
        for part in parts:
            split = re.split(sep, part, maxsplit=1)
            new_parts.extend(split)
        parts = new_parts
    return [p.strip() for p in parts if p.strip()] or [query]
