#!/usr/bin/env python3
"""Embedding client — Ollama-based text embeddings for semantic memory recall.

Uses local Ollama embedding models (nomic-embed-text recommended).
No external API key needed, runs entirely on local GPU/CPU.
"""
from __future__ import annotations
import json, math, hashlib
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError

OLLAMA_BASE = 'http://localhost:11434'
EMBED_MODEL = 'nomic-embed-text'  # 261MB, fast
EMBED_DIM = 768
CACHE_SIZE = 1000

_embed_cache: dict[str, list[float]] = {}
_cache_order: list[str] = []


def _ck(text: str) -> str:
    return hashlib.md5(text.encode('utf-8')).hexdigest()


def get_embedding(text: str, model: str = EMBED_MODEL) -> list[float]:
    """Get embedding vector for text via Ollama API."""
    text = ' '.join(text.split())[:8000]
    key = _ck(text)
    if key in _embed_cache:
        return _embed_cache[key]

    url = f'{OLLAMA_BASE}/api/embed'
    body = json.dumps({'model': model, 'input': text}).encode()
    try:
        req = Request(url, data=body, headers={'Content-Type': 'application/json'})
        with urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read())
        embedding = data.get('embedding') or data.get('embeddings', [[None]])[0]
        if not embedding:
            return []
    except Exception as e:
        print(f'[embed] Ollama error: {e}')
        return []

    # LRU cache
    if len(_embed_cache) >= CACHE_SIZE:
        old = _cache_order.pop(0) if _cache_order else ''
        _embed_cache.pop(old, None)
    _embed_cache[key] = embedding
    _cache_order.append(key)
    return embedding


def compute_similarity(v1: list[float], v2: list[float]) -> float:
    """Cosine similarity (0.0–1.0)."""
    if not v1 or not v2:
        return 0.0
    dot = sum(a * b for a, b in zip(v1, v2))
    n1 = math.sqrt(sum(a * a for a in v1))
    n2 = math.sqrt(sum(b * b for b in v2))
    return dot / (n1 * n2) if n1 and n2 else 0.0


def get_query_embedding(query: str) -> list[float]:
    return get_embedding(query)


def get_fact_embedding(fact: dict) -> list[float]:
    """Build searchable text from a fact dict and embed."""
    parts = []
    for key in ('gene', 'celltype', 'disease', 'intent', 'context',
                'entity', 'target', 'relation'):
        val = fact.get(key)
        if isinstance(val, str):
            parts.append(val)
        elif isinstance(val, list):
            parts.extend(str(v) for v in val)
    text = ' '.join(parts) if parts else str(fact.get('fact_data', ''))
    return get_embedding(text) if text else []


def is_ollama_available() -> bool:
    """Quick health check — is Ollama running with our model?"""
    try:
        req = Request(f'{OLLAMA_BASE}/api/tags', method='GET')
        with urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read())
            models = {m['name'].split(':')[0] for m in data.get('models', [])}
            return EMBED_MODEL.split(':')[0] in models
    except Exception:
        return False
