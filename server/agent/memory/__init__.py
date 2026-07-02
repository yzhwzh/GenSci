#!/usr/bin/env python3
"""Memory package — layered architecture for GenSci Agent.

Layers:
  - Procedural (Layer 3): Static skill definitions → SkillRetriever
  - Working   (Layer 2):  Conversation facts → AgentMemory (SQLite)
  - Entity    (Layer 1):  Structured entities → EntityMemory (SQLite)
  - Semantic  (Layer 0):  Embedding-based retrieval → embed.py (Ollama)

Combined interface: LayeredMemory
"""
from __future__ import annotations

from .working import AgentMemory
from .entities import EntityMemory, extract_from_tool
from .layered import LayeredMemory
from .embed import get_embedding, compute_similarity, is_ollama_available

__all__ = [
    'AgentMemory',
    'LayeredMemory',
    'EntityMemory',
    'extract_from_tool',
    'get_embedding',
    'compute_similarity',
    'is_ollama_available',
]
