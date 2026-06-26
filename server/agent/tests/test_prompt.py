"""Tests for Dynamic Prompt Assembler."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.prompt import assemble_prompt

def test_prompt_includes_static_part():
    prompt = assemble_prompt("show ACE2 expression", [], 'expression')
    assert 'single-cell data analysis assistant' in prompt
    assert 'TOOLS' in prompt

def test_prompt_has_no_summary_rule():
    prompt = assemble_prompt("show ACE2", [], 'expression')
    assert "NEVER call get_data_summary" in prompt

def test_prompt_respects_intent_routing():
    prompt = assemble_prompt("show ACE2", [], 'expression')
    assert "expression" in prompt.lower()

def test_prompt_size_under_50kb():
    prompt = assemble_prompt("show ACE2", [], 'expression')
    assert len(prompt) < 50000, f"Too large: {len(prompt)}"

def test_prompt_with_tool_results():
    prompt = assemble_prompt("show ACE2", [
        {'name': 'get_gene_expression', 'result': {'gene': 'ACE2'}},
    ], 'expression')
    assert 'ACE2' in prompt

def test_prompt_significantly_smaller_than_old():
    old_size = 67000
    prompt = assemble_prompt("summarize dataset", [], 'summary')
    assert len(prompt) < 35000, f"Too large: {len(prompt)} vs old {old_size}"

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
