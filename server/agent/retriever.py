#!/usr/bin/env python3
"""Skill Retriever — builds keyword index and retrieves Top-N relevant skills."""
from __future__ import annotations
import re
import math
from typing import Any
from collections import Counter


class SkillRetriever:
    """Keyword-based TF-IDF skill retriever."""

    def __init__(self):
        self._index: list[dict[str, Any]] = []
        self._idf: dict[str, float] = {}
        self._n_docs = 0

    @property
    def index_size(self) -> int:
        return len(self._index)

    def build_index(self, skill_registry: dict) -> None:
        self._index = []
        for name, sdef in skill_registry.items():
            if not sdef.func:
                continue
            texts = [sdef.description]
            if hasattr(sdef, 'params') and sdef.params:
                for p in sdef.params:
                    texts.append(p.description)
            if sdef.func and sdef.func.__doc__:
                texts.append(sdef.func.__doc__)
            from skills import get_skill_content
            md = get_skill_content(name)
            if md:
                texts.append(md[:2000])
            combined = ' '.join(texts)
            self._index.append({
                'name': name,
                'description': sdef.description,
                'tokens': self._tokenize(combined),
            })
        self._n_docs = len(self._index)
        self._compute_idf()

    def retrieve(self, query: str, intent: str = '', top_n: int = 7) -> list[dict]:
        intent_boost: dict[str, list[str]] = {
            'summary': ['get_data_summary'],
            'expression': ['get_gene_expression', 'expression_plot'],
            'marker': ['find_marker_genes'],
            'deg': ['differential_expression'],
            'related_genes': ['find_related_genes'],
            'pathway': ['pathway_enrichment'],
            'communication': ['cell_communication'],
            'trajectory': ['trajectory_inference'],
            'annotation': ['gene_annotation', 'subcluster_annotation'],
            'perturbation': ['perturbation_analysis'],
            'regulatory_network': ['gene_regulatory_network'],
            'subcluster': ['subcluster_annotation'],
        }
        query_tokens = self._tokenize(query)
        scored = []
        for doc in self._index:
            score = self._cosine_similarity(query_tokens, doc['tokens'])
            if intent and intent in intent_boost:
                if doc['name'] in intent_boost[intent]:
                    score *= 1.5
            scored.append({'name': doc['name'], 'description': doc['description'], 'score': round(score, 4)})
        scored.sort(key=lambda x: x['score'], reverse=True)
        return scored[:top_n]

    def _tokenize(self, text: str) -> dict[str, float]:
        text = re.sub(r'[^a-z0-9\s\-_]', ' ', text.lower())
        terms = text.split()
        stopwords = {
            'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
            'this', 'that', 'these', 'those', 'to', 'of', 'in', 'for',
            'on', 'and', 'or', 'with', 'from', 'by', 'at', 'as',
            'do', 'does', 'did', 'will', 'would', 'can', 'could',
            'may', 'might', 'shall', 'should', 'has', 'have', 'had',
            'not', 'no', 'nor', 'use', 'used', 'using', 'get', 'gets',
            'show', 'shows', 'find', 'finds', 'run', 'runs',
            'path', 'column', 'value', 'name', 'type', 'default',
        }
        terms = [t for t in terms if len(t) > 2 and t not in stopwords]
        tf: dict[str, float] = {}
        for t in terms:
            tf[t] = tf.get(t, 0) + 1
        for t in tf:
            tf[t] = 1 + math.log10(tf[t])
        return tf

    def _compute_idf(self) -> None:
        doc_freq: Counter[str] = Counter()
        for doc in self._index:
            for term in doc['tokens']:
                doc_freq[term] += 1
        self._idf = {term: math.log10(self._n_docs / (1 + freq)) + 1
                     for term, freq in doc_freq.items()}

    def _cosine_similarity(self, q_tf: dict[str, float], d_tf: dict[str, float]) -> float:
        if not q_tf or not d_tf:
            return 0.0
        q_vec = {t: f * self._idf.get(t, 1.0) for t, f in q_tf.items()}
        d_vec = {t: f * self._idf.get(t, 1.0) for t, f in d_tf.items()}
        dot = sum(q_vec.get(t, 0) * d_vec.get(t, 0) for t in set(q_vec) | set(d_vec))
        qm = math.sqrt(sum(v * v for v in q_vec.values()))
        dm = math.sqrt(sum(v * v for v in d_vec.values()))
        return dot / (qm * dm) if qm and dm else 0.0
