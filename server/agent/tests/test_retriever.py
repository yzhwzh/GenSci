"""Tests for the Skill Retriever."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.retriever import SkillRetriever

def setup():
    from skills import SKILL_REGISTRY
    r = SkillRetriever()
    r.build_index(SKILL_REGISTRY)
    return r

def test_retriever_returns_top_skills():
    r = setup()
    results = r.retrieve("show ACE2 expression by cell type")
    assert len(results) > 0, "Should return at least one skill"
    assert len(results) <= 7, f"Should return at most 7, got {len(results)}"

def test_retriever_expression_returns_expression_skills():
    r = setup()
    results = r.retrieve("show ACE2 expression by cell type", intent='expression')
    names = [s['name'] for s in results]
    assert 'get_gene_expression' in names
    assert 'expression_plot' in names

def test_retriever_marker_returns_marker_skills():
    r = setup()
    results = r.retrieve("find marker genes", intent='marker')
    names = [s['name'] for s in results]
    assert 'find_marker_genes' in names

def test_retriever_deg_returns_deg_skills():
    r = setup()
    results = r.retrieve("DEG between Disease and Control", intent='deg')
    names = [s['name'] for s in results]
    assert 'differential_expression' in names

def test_retriever_summary_returns_summary():
    r = setup()
    results = r.retrieve("summarize dataset", intent='summary')
    names = [s['name'] for s in results]
    assert 'get_data_summary' in names

def test_retriever_excludes_irrelevant_skills():
    r = setup()
    results = r.retrieve("show ACE2 expression", intent='expression')
    names = [s['name'] for s in results]
    assert 'trajectory_inference' not in names
    assert 'cell_communication' not in names

def test_retriever_built_from_live_registry():
    r = setup()
    assert r.index_size > 0
    assert r.index_size >= 22

if __name__ == '__main__':
    tests = [fn for fn in dir() if fn.startswith('test_')]
    passed = 0; failed = 0
    for name in tests:
        try:
            globals()[name](); print(f'  ✅ {name}'); passed += 1
        except Exception as e:
            print(f'  ❌ {name}: {e}'); failed += 1
    print(f'\n{passed}/{passed+failed} passed')
    sys.exit(1 if failed else 0)
