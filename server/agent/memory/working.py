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
            fact_data TEXT NOT NULL)''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_facts_session ON facts(session_id)')
        conn.commit(); conn.close()

    def store_fact(self, session_id: str, fact: dict) -> None:
        fact['timestamp'] = datetime.now().isoformat()
        self._conn.execute('INSERT INTO facts (session_id, timestamp, fact_data) VALUES (?,?,?)',
                           (session_id, fact['timestamp'], json.dumps(fact)))
        self._conn.commit()

    def recall(self, session_id: str, gene: str = '', intent: str = '',
               max_results: int = 10) -> list[dict]:
        cursor = self._conn.execute('SELECT fact_data FROM facts WHERE session_id = ?', (session_id,))
        results = []
        for row in cursor.fetchall():
            fact = json.loads(row['fact_data'])
            if gene and gene.upper() not in fact.get('gene', '').upper(): continue
            if intent and fact.get('intent', '') != intent: continue
            results.append(fact)
        results.sort(key=lambda x: x.get('timestamp', ''), reverse=True)
        return results[:max_results]

    def extract_and_store(self, session_id: str, messages: list[dict]) -> None:
        from ..intent import classify, GENE_PATTERN, EXCLUDED_WORDS
        for msg in messages:
            if msg.get('role') != 'user': continue
            content = msg.get('content', '')
            intent_result = classify(content)
            matches = GENE_PATTERN.findall(content.upper())
            genes = [m for m in matches if len(m) >= 2 and m not in EXCLUDED_WORDS]
            celltype = intent_result.get('celltype', '')
            fact: dict = {'intent': intent_result['intent']}
            if genes:
                fact['gene'] = genes[0]
                if len(genes) > 1: fact['genes'] = genes
            if celltype: fact['celltype'] = celltype
            if len(fact) > 1:
                self.store_fact(session_id, fact)

    def clear_session(self, session_id: str) -> None:
        self._conn.execute('DELETE FROM facts WHERE session_id = ?', (session_id,))
        self._conn.commit()
