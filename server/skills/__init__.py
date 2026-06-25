"""GenSci Skills — Plugin-style.

Each subdirectory with SKILL.md = one skill, auto-detected.
Optional __init__.py adds a registered function (tool calling).
"""

from __future__ import annotations
import os
import re
import importlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, ParamSpec, TypeVar

P = ParamSpec('P')
R = TypeVar('R')


@dataclass
class ParamDef:
    name: str
    type: str
    description: str
    required: bool = True
    enum: list[str] | None = None


@dataclass
class SkillDef:
    name: str
    description: str
    params: list[ParamDef]
    func: Callable[..., Any] | None = None  # None = SKILL.md only, no registered function

    def to_openai_tool(self) -> dict:
        """If there's a registered function, expose as tool.
        Otherwise the LLM reads SKILL.md and generates code."""
        if self.func is None:
            return None  # not a callable tool
        properties = {}
        required = []
        for p in self.params:
            prop: dict = {'type': p.type, 'description': p.description}
            if p.enum:
                prop['enum'] = p.enum
            properties[p.name] = prop
            if p.required:
                required.append(p.name)
        return {
            'type': 'function',
            'function': {
                'name': self.name,
                'description': self.description,
                'parameters': {
                    'type': 'object',
                    'properties': properties,
                    'required': required,
                },
            },
        }


SKILL_REGISTRY: dict[str, SkillDef] = {}


def register_skill(name: str, description: str, params: list[ParamDef]):
    def decorator(func):
        SKILL_REGISTRY[name] = SkillDef(name=name, description=description, params=params, func=func)
        return func
    return decorator


def get_skill(name: str) -> SkillDef | None:
    return SKILL_REGISTRY.get(name)


def list_skills() -> list[SkillDef]:
    return list(SKILL_REGISTRY.values())


def get_openai_tools() -> list[dict]:
    """Only return tools that have registered functions."""
    return [s.to_openai_tool() for s in SKILL_REGISTRY.values() if s.to_openai_tool() is not None]


def get_all_skill_metas() -> list[dict]:
    """Return metadata for ALL skills (with or without registered functions)."""
    result = []
    for s in SKILL_REGISTRY.values():
        meta = {'name': s.name, 'description': s.description, 'has_tool': s.func is not None}
        # Check for SKILL.md content
        skill_path = _skills_path / s.name / 'SKILL.md'
        if skill_path.exists():
            meta['has_skill_md'] = True
            front = _parse_frontmatter(skill_path.read_text())
            meta['title'] = front.get('title', '')
            meta['summary'] = front.get('summary', '')
        else:
            meta['has_skill_md'] = False
        result.append(meta)
    return result


def get_skill_content(name: str) -> str | None:
    """Read SKILL.md content (minus frontmatter) for LLM reference."""
    _path = _skills_path / name / 'SKILL.md'
    if _path.exists():
        text = _path.read_text()
        text = re.sub(r'^---.*?---\s*', '', text, flags=re.DOTALL)
        return text.strip()
    return None


def get_skill_md_path(name: str) -> str | None:
    """Get the SKILL.md file path for a skill."""
    _path = _skills_path / name / 'SKILL.md'
    return str(_path) if _path.exists() else None


_skills_path = Path(__file__).parent


def _parse_frontmatter(text: str) -> dict:
    match = re.match(r'^---\s*\n(.*?)\n---', text, re.DOTALL)
    if not match:
        return {}
    meta = {}
    for line in match.group(1).strip().split('\n'):
        if ':' in line:
            key, _, value = line.partition(':')
            meta[key.strip()] = value.strip().strip('"\'')
    return meta


# ── Discover directories ──────────────────────────────────────
for _entry in sorted(os.listdir(_skills_path)):
    if _entry.startswith('_') or _entry.startswith('.'):
        continue
    _dir = _skills_path / _entry
    if not _dir.is_dir():
        continue

    _init_file = _dir / '__init__.py'
    _skill_file = _dir / 'SKILL.md'

    # 1. If __init__.py exists, import it (may register functions via @register_skill)
    if _init_file.exists():
        try:
            importlib.import_module(f'{__name__}.{_entry}')
        except Exception as e:
            print(f'[skills] Warning: {_entry}/__init__.py import failed: {e}')

    # 2. If SKILL.md exists but NO registered function, create a doc-only skill entry
    if _skill_file.exists() and _entry not in SKILL_REGISTRY:
        try:
            text = _skill_file.read_text()
            meta = _parse_frontmatter(text)
            desc = meta.get('description', '') or f'Single-cell analysis skill: {_entry}'
            SKILL_REGISTRY[_entry] = SkillDef(
                name=_entry,
                description=desc,
                params=[],  # no registered function params
                func=None,  # doc-only skill
            )
        except Exception:
            pass
