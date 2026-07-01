#!/usr/bin/env python3
"""Memory package — layered architecture for GenSci Agent.

Layers:
  - Procedural (Layer 3): Static skill definitions → SkillRetriever
  - Working   (Layer 2):  Conversation facts → AgentMemory (SQLite)
  - Entity    (Layer 1):  Structured entities → EntityMemory (SQLite)

Combined interface: LayeredMemory
"""
from __future__ import annotations

from .working import AgentMemory
from .entities import EntityMemory, extract_from_tool
from .layered import LayeredMemory

__all__ = [
    'AgentMemory',       # backward compatible
    'LayeredMemory',     # new combined interface
    'EntityMemory',      # structured entity store
    'extract_from_tool', # zero-cost entity extraction
]
