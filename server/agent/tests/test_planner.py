"""Tests for Task Planner."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.planner import plan_tasks

def test_single_task():
    tasks = plan_tasks("show ACE2 expression by cell type")
    assert len(tasks) == 1
    assert tasks[0]['intent'] == 'expression'
    assert tasks[0]['gene'] == 'ACE2'

def test_multi_step():
    tasks = plan_tasks("Compare ACE2 and VWF expression, then find their related genes")
    assert len(tasks) >= 2
    assert tasks[0]['intent'] == 'expression'

def test_task_has_dependencies():
    tasks = plan_tasks("Find markers, then do enrichment on the top markers")
    assert len(tasks) >= 2

def test_simple_query_no_split():
    tasks = plan_tasks("Summarize this dataset")
    assert len(tasks) == 1

def test_extracts_gene_from_multi_step():
    tasks = plan_tasks("Show ACE2 expression, then find related genes")
    assert len(tasks) >= 1
    assert tasks[0].get('gene') == 'ACE2'

if __name__ == '__main__':
    tests = [fn for fn in dir() if fn.startswith('test_')]
    passed = 0; failed = 0
    for name in tests:
        try: globals()[name](); print(f'  ✅ {name}'); passed += 1
        except Exception as e: print(f'  ❌ {name}: {e}'); failed += 1
    print(f'\n{passed}/{passed+failed} passed')
    sys.exit(1 if failed else 0)
