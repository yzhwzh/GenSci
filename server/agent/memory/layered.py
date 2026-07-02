#!/usr/bin/env python3
"""LayeredMemory — combines working memory + entity memory with scored recall.

Architecture:
  Layer 3 (Procedural): Static skill definitions — handled by SkillRetriever
  Layer 2 (Working):    Conversation facts — AgentMemory (SQLite)
  Layer 1 (Entity):     Structured entities (gene/disease/celltype) — EntityMemory

The recall pipeline merges results from both storage layers and ranks them
by recency, importance, and relevance to the current query.
"""
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any

from .working import AgentMemory
from .entities import EntityMemory, extract_from_tool
from .embed import compute_similarity, get_query_embedding


class LayeredMemory:
    """Three-layer memory with scored recall + semantic embedding.

    Usage:
        memory = LayeredMemory()
        past = memory.recall(session_id, query="ACE2 expression")
        memory.record_tool_call(session_id, "expression_plot", args, result)
        memory.extract_and_store(session_id, messages)
    """

    def __init__(self, db_path: str = ''):
        self.working = AgentMemory(db_path)
        self.entities = EntityMemory(db_path)
        self._query_emb: list[float] | None = None

    # ── Recall ──────────────────────────────────────────────────

    def recall(self, session_id: str, max_results: int = 5,
               query: str = '', gene: str = '', intent: str = '') -> list[dict]:
        """Scored + semantic recall across all memory layers."""
        if query:
            self._query_emb = get_query_embedding(query)

        facts = self.working.recall(session_id, gene=gene, intent=intent,
                                    max_results=max_results * 3,
                                    include_embedding=True)

        entity_results: list[dict] = []
        for etype in ('gene', 'disease', 'celltype', 'comparison'):
            entity_results.extend(self.entities.query(session_id, entity_type=etype, limit=5))

        entity_facts = []
        for e in entity_results:
            ctx = e.get('context', '')
            if ctx:
                entity_facts.append({
                    'intent': f"entity:{e['entity_type']}",
                    'entity': e['entity_name'],
                    'relation': e['relation'],
                    'target': e['target_name'],
                    'context': ctx,
                    'importance': e.get('importance', 1),
                    'accessed_count': e.get('accessed_count', 1),
                })

        combined = self._score_and_rank(facts + entity_facts, query)
        for item in combined:
            item.pop('_embedding', None)
        self._query_emb = None
        return combined[:max_results]

    def recall_entities(self, session_id: str, entity_type: str = '',
                         limit: int = 10) -> list[dict]:
        """Direct entity recall without scoring — for structured display."""
        return self.entities.query(session_id, entity_type=entity_type, limit=limit)

    # ── Storage ─────────────────────────────────────────────────

    def record_tool_call(self, session_id: str, name: str,
                          args: dict, result: Any) -> None:
        """Zero-cost entity extraction from tool call.

        No additional LLM call — entities are derived from parameters.
        """
        entities = extract_from_tool(name, args, result)
        if entities:
            self.entities.store_batch(session_id, entities)

    def extract_and_store(self, session_id: str, messages: list[dict]) -> None:
        """Extract conversation facts and store in working memory."""
        self.working.extract_and_store(session_id, messages)

    # ── Scoring ─────────────────────────────────────────────────

    def _score_and_rank(self, items: list[dict], query: str) -> list[dict]:
        """Score items by semantic similarity + recency + importance."""
        if not items:
            return []

        now = datetime.now(timezone.utc)
        scored: list[tuple[float, dict]] = []
        query_upper = query.upper() if query else ''

        for item in items:
            score = 0.0

            # 1. Semantic similarity (0-0.5) — NEW, highest weight
            stored_emb = item.get('_embedding')
            if stored_emb and self._query_emb:
                sim = compute_similarity(self._query_emb, stored_emb)
                score += sim * 0.5
            else:
                # Fallback: keyword matching gives partial semantic score
                if query_upper:
                    for field in ('entity', 'gene', 'target', 'context'):
                        val = item.get(field, '')
                        if isinstance(val, str) and query_upper in val.upper():
                            score += 0.1
                score += 0.05  # base for no-embedding items

            # 2. Recency (0-0.25)
            ts = item.get('timestamp', '')
            if ts:
                try:
                    dt = datetime.fromisoformat(ts)
                    hours_ago = (now - dt.replace(tzinfo=timezone.utc)).total_seconds() / 3600
                    score += max(0, 0.25 - hours_ago * 0.005)
                except (ValueError, TypeError):
                    score += 0.05
            else:
                score += 0.15  # entity facts (no timestamp)

            # 3. Importance (0-0.15)
            importance = item.get('importance', 1)
            score += min(0.15, importance * 0.03)

            # 4. Access count (0-0.05)
            access_count = item.get('accessed_count', 1)
            score += min(0.05, access_count * 0.01)

            # 5. Entity type bonus (0-0.05)
            etype = item.get('entity_type', item.get('intent', ''))
            if 'gene' in str(etype).lower():
                score += 0.05
            elif 'disease' in str(etype).lower():
                score += 0.03

            scored.append((min(1.0, score), item))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item for _, item in scored]

    # ── Utilities ───────────────────────────────────────────────

    def format_for_prompt(self, items: list[dict]) -> str:
        """Format recalled items as a prompt context block."""
        if not items:
            return ''
        parts = ['\n\n=== Previous Session Context ===']
        for item in items:
            context = item.get('context', '')
            if context:
                parts.append(f'  • {context}')
            elif item.get('gene'):
                parts.append(f'  • gene: {item["gene"]}')
        return '\n'.join(parts)

    def clear_session(self, session_id: str) -> None:
        self.working.clear_session(session_id)
        self.entities.clear_session(session_id)
