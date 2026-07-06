#!/usr/bin/env python3
"""Working Memory — short-term conversation facts, SQLite-backed.

Original AgentMemory class. Maintained for backward compatibility.
Stores user intents, mentioned genes, cell types extracted from messages.
"""
from __future__ import annotations
import json, sqlite3, threading
from datetime import datetime
from typing import Any


class AgentMemory:
    """Persistent long-term memory using SQLite."""

    def __init__(self, db_path: str = ''):
        if not db_path:
            db_path = '/tmp/gensci_agent_memory.db'
        self._db_path = db_path
        self._local = threading.local()
        self._init_db()

    @property
    def _conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(self._db_path)
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute('PRAGMA journal_mode=WAL')
        return self._local.conn

    def _init_db(self) -> None:
        conn = sqlite3.connect(self._db_path)
        conn.execute('''CREATE TABLE IF NOT EXISTS facts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            fact_data TEXT NOT NULL,
            embedding BLOB DEFAULT NULL)''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_facts_session ON facts(session_id)')
        # Migration for older DBs without embedding column
        try:
            conn.execute('ALTER TABLE facts ADD COLUMN embedding BLOB DEFAULT NULL')
        except sqlite3.OperationalError:
            pass  # already exists
        conn.commit(); conn.close()

    def store_fact(self, session_id: str, fact: dict, embedding: bytes | None = None) -> None:
        fact['timestamp'] = datetime.now().isoformat()
        self._conn.execute(
            'INSERT INTO facts (session_id, timestamp, fact_data, embedding) VALUES (?,?,?,?)',
            (session_id, fact['timestamp'], json.dumps(fact), embedding))
        self._conn.commit()

    def recall(self, session_id: str, gene: str = '', intent: str = '',
               max_results: int = 10, include_embedding: bool = False) -> list[dict]:
        cols = 'fact_data' if not include_embedding else 'fact_data, embedding'
        cursor = self._conn.execute(f'SELECT {cols} FROM facts WHERE session_id = ?', (session_id,))
        results = []
        for row in cursor.fetchall():
            fact = json.loads(row['fact_data'])
            if gene and gene.upper() not in fact.get('gene', '').upper(): continue
            if intent and fact.get('intent', '') != intent: continue
            if include_embedding:
                try:
                    raw = row['embedding']
                    if raw:
                        import struct
                        dim = len(raw) // 4
                        fact['_embedding'] = list(struct.unpack(f'{dim}f', raw))
                except (KeyError, IndexError, TypeError):
                    pass
            results.append(fact)
        results.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        return results[:max_results]

    def extract_and_store(self, session_id: str, messages: list[dict]) -> None:
        from skills._loader import extract_gene, GENE_PATTERN, EXCLUDED_WORDS
        for msg in messages:
            if msg.get('role') != 'user': continue
            content = msg.get('content', '')
            intent_result = {"intent": "unknown", "gene": extract_gene(content), "celltype": None}
            matches = GENE_PATTERN.findall(content.upper())
            genes = [m for m in matches if len(m) >= 2 and m not in EXCLUDED_WORDS]
            celltype = intent_result.get('celltype', '')
            fact: dict = {'intent': intent_result['intent']}
            if genes:
                fact['gene'] = genes[0]
                if len(genes) > 1: fact['genes'] = genes
            if celltype: fact['celltype'] = celltype
            if len(fact) > 1:
                # Compute embedding for semantic retrieval
                emb: bytes | None = None
                try:
                    from .embed import get_fact_embedding
                    vec = get_fact_embedding(fact)
                    if vec:
                        import struct
                        emb = struct.pack(f'{len(vec)}f', *vec)
                except Exception:
                    pass  # embedding failure is non-critical
                self.store_fact(session_id, fact, embedding=emb)

    def clear_session(self, session_id: str) -> None:
        self._conn.execute('DELETE FROM facts WHERE session_id = ?', (session_id,))
        self._conn.commit()
