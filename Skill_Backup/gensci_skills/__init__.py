#!/usr/bin/env python3
"""GenSci v3 — Skill registry for LLM-powered data analysis.

Each skill wraps an OmicVerse function (or direct anndata operation)
and exposes name/description/parameters JSON Schema for LLM tool calling.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable, ParamSpec, TypeVar

P = ParamSpec('P')
R = TypeVar('R')


@dataclass
class ParamDef:
    name: str
    type: str  # 'string', 'number', 'integer', 'boolean', 'array'
    description: str
    required: bool = True
    enum: list[str] | None = None


@dataclass
class SkillDef:
    name: str
    description: str
    params: list[ParamDef]
    func: Callable[..., Any]

    def to_openai_tool(self) -> dict:
        """Convert to OpenAI-compatible tool definition."""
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


# Global skill registry
SKILL_REGISTRY: dict[str, SkillDef] = {}


def register_skill(name: str, description: str, params: list[ParamDef]):
    """Decorator to register a function as a callable skill."""
    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        SKILL_REGISTRY[name] = SkillDef(
            name=name,
            description=description,
            params=params,
            func=func,
        )
        return func
    return decorator


def get_skill(name: str) -> SkillDef | None:
    return SKILL_REGISTRY.get(name)


def list_skills() -> list[SkillDef]:
    return list(SKILL_REGISTRY.values())


def get_openai_tools() -> list[dict]:
    """Get all skills as OpenAI-compatible tool definitions."""
    return [s.to_openai_tool() for s in SKILL_REGISTRY.values()]


# Auto-discover all skill_*.py modules
import importlib
import pkgutil
for mod_info in pkgutil.iter_modules(__path__):
    if mod_info.name.startswith('skill_'):
        importlib.import_module(f'{__name__}.{mod_info.name}')
