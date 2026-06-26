"""Tests for Long-term Memory module."""
import sys, os, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.memory import AgentMemory

def test_memory_store_and_recall():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        mem = AgentMemory(db_path)
        mem.store_fact('session_1', {'gene': 'ACE2', 'celltype': 'Epithelial', 'intent': 'expression'})
        mem.store_fact('session_1', {'gene': 'VWF', 'intent': 'expression'})
        recalled = mem.recall(session_id='session_1')
        assert len(recalled) == 2, f"Expected 2 facts, got {len(recalled)}"
        assert {r['gene'] for r in recalled} == {'ACE2', 'VWF'}
    finally:
        os.unlink(db_path)

def test_memory_recall_by_gene():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        mem = AgentMemory(db_path)
        mem.store_fact('s1', {'gene': 'ACE2', 'intent': 'expression'})
        mem.store_fact('s1', {'gene': 'VWF', 'intent': 'expression'})
        results = mem.recall(session_id='s1', gene='ACE2')
        assert len(results) == 1
        assert results[0]['gene'] == 'ACE2'
    finally:
        os.unlink(db_path)

def test_memory_recall_by_intent():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        mem = AgentMemory(db_path)
        mem.store_fact('s1', {'gene': 'ACE2', 'intent': 'expression'})
        mem.store_fact('s1', {'gene': 'TP53', 'intent': 'marker'})
        results = mem.recall(session_id='s1', intent='marker')
        assert len(results) == 1
        assert results[0]['gene'] == 'TP53'
    finally:
        os.unlink(db_path)

def test_memory_empty_db():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        mem = AgentMemory(db_path)
        results = mem.recall(session_id='nonexistent')
        assert results == []
    finally:
        os.unlink(db_path)

def test_memory_extracts_facts_from_messages():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        mem = AgentMemory(db_path)
        messages = [
            {'role': 'user', 'content': 'show ACE2 expression in Epithelial cells'},
            {'role': 'assistant', 'content': 'ACE2 is expressed at 0.5 in Epithelial'},
        ]
        mem.extract_and_store('session_1', messages)
        recalled = mem.recall(session_id='session_1')
        assert len(recalled) > 0
        genes = [r.get('gene', '') for r in recalled]
        assert any('ACE2' in g for g in genes)
    finally:
        os.unlink(db_path)

def test_memory_limits_recall():
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as f:
        db_path = f.name
    try:
        mem = AgentMemory(db_path)
        for i in range(20):
            mem.store_fact('s1', {'gene': f'GENE{i}', 'intent': 'expression'})
        results = mem.recall(session_id='s1', max_results=5)
        assert len(results) <= 5
    finally:
        os.unlink(db_path)

if __name__ == '__main__':
    tests = [fn for fn in dir() if fn.startswith('test_')]
    passed = 0; failed = 0
    for name in tests:
        try: globals()[name](); print(f'  ✅ {name}'); passed += 1
        except Exception as e: print(f'  ❌ {name}: {e}'); failed += 1
    print(f'\n{passed}/{passed+failed} passed')
    sys.exit(1 if failed else 0)
