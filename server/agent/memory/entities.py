#!/usr/bin/env python3
"""Entity Memory — structured entity extraction and storage.

Maintains a knowledge graph of typed entities (genes, diseases, cell types)
extracted directly from tool call parameters — zero additional LLM cost.
"""
from __future__ import annotations
import json, sqlite3, re, threading
from datetime import datetime
from typing import Any


# ── Tool → Entity extraction rules ──────────────────────────────
# Maps tool name to extraction function.
# Each function returns a list of entity dicts.
# Zero LLM cost — reads directly from tool call args and result.

def extract_from_tool(name: str, args: dict, result: Any) -> list[dict]:
    """Extract structured entities from a tool call.

    Returns list of dicts with keys:
      entity_type, entity_name, relation, target_type, target_name, context
    """
    extractors: dict[str, callable] = {
        'expression_plot': _extract_expression_plot,
        'get_gene_expression': _extract_gene_expression,
        'find_related_genes': _extract_related_genes,
        'find_marker_genes': _extract_marker_genes,
        'statistical_analysis': _extract_statistical,
        'web_search': _extract_web_search,
        'gene_info': _extract_gene_info,
        'differential_expression': _extract_deg,
        'pathway_enrichment': _extract_pathway,
        'cell_communication': _extract_cell_comm,
        'trajectory_inference': _extract_trajectory,
        'export_tables': _extract_export,
    }
    fn = extractors.get(name)
    if fn:
        return fn(args, result)
    # Generic fallback: extract any 'gene' or 'cell_type' param
    return _extract_generic(name, args)


def _extract_expression_plot(args: dict, result: Any) -> list[dict]:
    entities = []
    gene = args.get('gene', '')
    if gene:
        entities.append({
            'entity_type': 'gene', 'entity_name': gene.upper(),
            'relation': 'expression_plotted', 'target_type': '', 'target_name': '',
            'context': f'基因 {gene} 的表达图已生成',
        })
    condition = args.get('condition_col', '')
    if condition:
        entities.append({
            'entity_type': 'meta', 'entity_name': condition,
            'relation': 'condition_column', 'target_type': '', 'target_name': '',
            'context': f'按 {condition} 分组的表达图',
        })
    return entities


def _extract_gene_expression(args: dict, result: Any) -> list[dict]:
    entities = []
    gene = args.get('gene', '')
    cell_type = args.get('cell_type', '')
    if gene:
        name = gene.upper()
        entities.append({
            'entity_type': 'gene', 'entity_name': name,
            'relation': 'expression_queried', 'target_type': 'dataset', 'target_name': '',
            'context': f'查询了 {gene} 的表达数据',
        })
        if cell_type:
            entities.append({
                'entity_type': 'gene', 'entity_name': name,
                'relation': 'expressed_in', 'target_type': 'celltype', 'target_name': cell_type,
                'context': f'{gene} 在 {cell_type} 中的表达',
            })
    return entities


def _extract_related_genes(args: dict, result: Any) -> list[dict]:
    entities = []
    genes_raw = args.get('genes', args.get('gene', ''))
    if isinstance(genes_raw, str) and genes_raw:
        genes = [g.strip().upper() for g in genes_raw.replace(',', ' ').split() if len(g.strip()) >= 2]
        for g in genes[:5]:
            entities.append({
                'entity_type': 'gene', 'entity_name': g,
                'relation': 'coexpression_analyzed', 'target_type': '', 'target_name': '',
                'context': f'分析了 {g} 的共表达基因',
            })
    return entities


def _extract_marker_genes(args: dict, result: Any) -> list[dict]:
    entities = []
    if isinstance(result, dict):
        cell_types = list(result.keys())[:10]
        for ct in cell_types:
            entities.append({
                'entity_type': 'celltype', 'entity_name': ct,
                'relation': 'markers_found', 'target_type': '', 'target_name': '',
                'context': f'找到了 {ct} 的标记基因',
            })
    return entities


def _extract_statistical(args: dict, result: Any) -> list[dict]:
    entities = []
    genes_raw = args.get('genes', args.get('gene', ''))
    if isinstance(genes_raw, str) and genes_raw:
        genes = [g.strip().upper() for g in genes_raw.replace(',', ' ').split() if len(g.strip()) >= 2]
        for g in genes[:3]:
            entities.append({
                'entity_type': 'gene', 'entity_name': g,
                'relation': 'statistically_analyzed', 'target_type': '', 'target_name': '',
                'context': f'对 {g} 做了统计分析',
            })
    test = args.get('test', '')
    if test:
        entities.append({
            'entity_type': 'method', 'entity_name': test,
            'relation': 'statistical_test_used', 'target_type': '', 'target_name': '',
            'context': f'使用了 {test} 检验',
        })
    return entities


def _extract_web_search(args: dict, result: Any) -> list[dict]:
    entities = []
    query = args.get('query', '')
    mode = args.get('mode', 'general')
    if query:
        diseases = _find_disease_terms(query)
        for d in diseases:
            entities.append({
                'entity_type': 'disease', 'entity_name': d,
                'relation': 'literature_searched', 'target_type': '', 'target_name': '',
                'context': f'搜索了 {d} 相关文献',
            })
        genes = _find_gene_terms(query)
        for g in genes:
            entities.append({
                'entity_type': 'gene', 'entity_name': g,
                'relation': 'gene_literature_searched', 'target_type': '', 'target_name': '',
                'context': f'搜索了 {g} 相关文献',
            })
        entities.append({
            'entity_type': 'search', 'entity_name': f'{mode}:{query[:40]}',
            'relation': mode, 'target_type': '', 'target_name': '',
            'context': f'{mode}搜索: {query[:60]}',
        })
    return entities


def _extract_gene_info(args: dict, result: Any) -> list[dict]:
    entities = []
    genes_raw = args.get('genes', '')
    if isinstance(genes_raw, str) and genes_raw:
        genes = [g.strip().upper() for g in genes_raw.replace(',', ' ').split() if len(g.strip()) >= 2]
        for g in genes[:5]:
            entities.append({
                'entity_type': 'gene', 'entity_name': g,
                'relation': 'info_retrieved', 'target_type': '', 'target_name': '',
                'context': f'查询了 {g} 的基因信息',
            })
    return entities


def _extract_deg(args: dict, result: Any) -> list[dict]:
    entities = []
    group1 = args.get('group1', args.get('group_a', ''))
    group2 = args.get('group2', args.get('group_b', ''))
    if group1 and group2:
        entities.append({
            'entity_type': 'comparison', 'entity_name': f'{group1}_vs_{group2}',
            'relation': 'differential_expression', 'target_type': '', 'target_name': '',
            'context': f'{group1} vs {group2} 差异表达分析',
        })
    return entities


def _extract_pathway(args: dict, result: Any) -> list[dict]:
    entities = []
    db = args.get('database', args.get('db', ''))
    if db:
        entities.append({
            'entity_type': 'pathway_db', 'entity_name': db,
            'relation': 'enrichment_used', 'target_type': '', 'target_name': '',
            'context': f'使用 {db} 数据库做富集分析',
        })
    return entities


def _extract_cell_comm(args: dict, result: Any) -> list[dict]:
    entities = []
    method = args.get('method', 'cellphonedb')
    entities.append({
        'entity_type': 'method', 'entity_name': f'cell_comm_{method}',
        'relation': 'cell_communication', 'target_type': '', 'target_name': '',
        'context': f'细胞通讯分析 ({method})',
    })
    return entities


def _extract_trajectory(args: dict, result: Any) -> list[dict]:
    entities = []
    root_cell = args.get('root_cell', '')
    if root_cell:
        entities.append({
            'entity_type': 'celltype', 'entity_name': root_cell,
            'relation': 'trajectory_root', 'target_type': '', 'target_name': '',
            'context': f'以 {root_cell} 为起点做轨迹推断',
        })
    return entities


def _extract_export(args: dict, result: Any) -> list[dict]:
    entities = []
    fmt = args.get('format', 'csv')
    entities.append({
        'entity_type': 'export', 'entity_name': fmt.upper(),
        'relation': 'table_exported', 'target_type': '', 'target_name': '',
        'context': f'导出了 {fmt} 格式表格',
    })
    return entities


def _extract_generic(name: str, args: dict) -> list[dict]:
    """Generic fallback — extract any gene or cell_type param."""
    entities = []
    gene = args.get('gene', '')
    if gene:
        entities.append({
            'entity_type': 'gene', 'entity_name': gene.upper(),
            'relation': f'tool_{name}', 'target_type': '', 'target_name': '',
            'context': f'{name}: 涉及基因 {gene}',
        })
    ct = args.get('cell_type', args.get('celltype', ''))
    if ct:
        entities.append({
            'entity_type': 'celltype', 'entity_name': ct,
            'relation': f'tool_{name}', 'target_type': '', 'target_name': '',
            'context': f'{name}: 涉及细胞类型 {ct}',
        })
    return entities


# ── Disease/gene term extraction helpers ────────────────────────

_COMMON_DISEASES = {
    'COPD', 'IPF', 'ILD', 'COVID', 'CANCER', 'TUMOR', 'FIBROSIS',
    'HYPERTENSION', 'DIABETES', 'ASTHMA', 'EMPHYSEMA', 'PNEUMONIA',
    'ALZHEIMER', 'PARKINSON', 'ARTHRITIS', 'CIRRHOSIS',
    '肺纤维化', '慢性阻塞', '肺病', '肿瘤', '癌症', '高血压', '糖尿病',
}


def _find_disease_terms(text: str) -> list[str]:
    """Find known disease terms in text."""
    upper = text.upper()
    found = []
    for d in sorted(_COMMON_DISEASES, key=len, reverse=True):
        if d in upper:
            found.append(d)
            upper = upper.replace(d, ' ' * len(d))
    return found


_GENE_LIKE = re.compile(r'\b[A-Z][A-Z0-9]{2,10}\b')


def _find_gene_terms(text: str) -> list[str]:
    """Find gene-like terms in text (upper case, 3-11 chars)."""
    from skills._loader import EXCLUDED_WORDS
    matches = _GENE_LIKE.findall(text.upper())
    return [m for m in matches if m not in EXCLUDED_WORDS][:5]


# ── Entity Memory Store ──────────────────────────────────────────

class EntityMemory:
    """Structured entity storage in SQLite.

    Stores typed entities with relations, enabling cross-session
    knowledge graph queries.
    """

    def __init__(self, db_path: str = ''):
        if not db_path:
            db_path = '/tmp/gensci_agent_entities.db'
        self._db_path = db_path
        self._local = threading.local()
        self._init_db()

    @property
    def _conn(self) -> sqlite3.Connection:
        if not hasattr(self._local, 'conn') or self._local.conn is None:
            self._local.conn = sqlite3.connect(self._db_path)
            self._local.conn.row_factory = sqlite3.Row
            self._local.conn.execute('PRAGMA journal_mode=WAL')
            self._local.conn.execute('PRAGMA synchronous=NORMAL')
        return self._local.conn

    def _init_db(self) -> None:
        conn = sqlite3.connect(self._db_path)
        conn.execute('''CREATE TABLE IF NOT EXISTS entities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            entity_type TEXT NOT NULL,
            entity_name TEXT NOT NULL,
            relation TEXT DEFAULT '',
            target_type TEXT DEFAULT '',
            target_name TEXT DEFAULT '',
            context TEXT DEFAULT '',
            importance INTEGER DEFAULT 1,
            created_at TEXT NOT NULL,
            accessed_count INTEGER DEFAULT 1
        )''')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_ent_session ON entities(session_id)')
        conn.execute('CREATE INDEX IF NOT EXISTS idx_ent_type ON entities(entity_type, entity_name)')
        conn.commit(); conn.close()

    def store(self, session_id: str, entity: dict) -> None:
        """Store an entity, or increment count if already exists."""
        now = datetime.now().isoformat()
        exists = self._conn.execute(
            '''SELECT id, accessed_count FROM entities
               WHERE session_id=? AND entity_type=? AND entity_name=?
               AND relation=? AND target_name=?''',
            (session_id, entity.get('entity_type', ''),
             entity.get('entity_name', ''), entity.get('relation', ''),
             entity.get('target_name', ''))
        ).fetchone()
        if exists:
            self._conn.execute(
                'UPDATE entities SET accessed_count=?, created_at=? WHERE id=?',
                (exists['accessed_count'] + 1, now, exists['id']))
        else:
            self._conn.execute(
                '''INSERT INTO entities
                   (session_id, entity_type, entity_name, relation,
                    target_type, target_name, context, importance, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)''',
                (session_id, entity.get('entity_type', ''),
                 entity.get('entity_name', ''), entity.get('relation', ''),
                 entity.get('target_type', ''), entity.get('target_name', ''),
                 entity.get('context', ''), entity.get('importance', 1), now))
        self._conn.commit()

    def store_batch(self, session_id: str, entities: list[dict]) -> None:
        for e in entities:
            self.store(session_id, e)

    def query(self, session_id: str, entity_type: str = '',
              entity_name: str = '', limit: int = 20) -> list[dict]:
        """Query entities by type and/or name."""
        sql = 'SELECT * FROM entities WHERE session_id=?'
        params: list[Any] = [session_id]
        if entity_type:
            sql += ' AND entity_type=?'
            params.append(entity_type)
        if entity_name:
            sql += ' AND entity_name=?'
            params.append(entity_name.upper())
        sql += ' ORDER BY accessed_count DESC, created_at DESC LIMIT ?'
        params.append(limit)
        cursor = self._conn.execute(sql, params)
        results = []
        for row in cursor.fetchall():
            results.append({
                'entity_type': row['entity_type'],
                'entity_name': row['entity_name'],
                'relation': row['relation'],
                'target_type': row['target_type'],
                'target_name': row['target_name'],
                'context': row['context'],
                'importance': row['importance'],
                'accessed_count': row['accessed_count'],
            })
        return results

    def get_genes(self, session_id: str, limit: int = 10) -> list[dict]:
        return self.query(session_id, entity_type='gene', limit=limit)

    def get_diseases(self, session_id: str, limit: int = 10) -> list[dict]:
        return self.query(session_id, entity_type='disease', limit=limit)

    def get_cell_types(self, session_id: str, limit: int = 10) -> list[dict]:
        return self.query(session_id, entity_type='celltype', limit=limit)

    def clear_session(self, session_id: str) -> None:
        self._conn.execute('DELETE FROM entities WHERE session_id=?', (session_id,))
        self._conn.commit()
