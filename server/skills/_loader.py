#!/usr/bin/env python3
"""SKILL.md 加载器 — 像 Claude Code 一样自动扫描和解析技能文件。"""
from __future__ import annotations
import re
from pathlib import Path

SKILLS_DIR = Path(__file__).parent


def parse_frontmatter(text: str) -> dict:
    """解析 SKILL.md 的 YAML frontmatter"""
    m = re.match(r'^---\s*\n(.*?)\n---\s*\n', text, re.DOTALL)
    if not m:
        return {}
    meta = {}
    for line in m.group(1).strip().split('\n'):
        if ':' in line:
            k, _, v = line.partition(':')
            meta[k.strip()] = v.strip().strip('"').strip("'")
    return meta


def scan_skills() -> list[dict]:
    """扫描 skills/*/SKILL.md，返回结构化列表"""
    skills = []
    for entry in sorted(SKILLS_DIR.iterdir()):
        skill_md = entry / 'SKILL.md'
        if not skill_md.is_file():
            continue
        text = skill_md.read_text(encoding='utf-8')
        meta = parse_frontmatter(text)
        scripts_dir = entry / 'scripts'
        skills.append({
            'name': meta.get('name') or entry.name,
            'description': meta.get('description') or '',
            'instructions': text,
            'scripts_dir': str(scripts_dir) if scripts_dir.is_dir() else None,
            'folder': entry.name,
        })
    return skills


def format_skills_for_prompt(skills: list[dict]) -> str:
    """将可用技能格式化为 LLM 可读文本"""
    if not skills:
        return ''
    parts = ['\n\n## 可用技能']
    for s in skills:
        parts.append(f'- {s["name"]}: {s["description"] or "无描述"}')
    parts.append('\n根据用户问题选择最合适的技能。')
    return '\n'.join(parts)
