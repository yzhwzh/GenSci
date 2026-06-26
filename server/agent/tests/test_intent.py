"""Tests for the Intent Classifier."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
from agent.intent import classify

def test_classify_summary():
    result = classify("Summarize this dataset")
    assert result['intent'] == 'summary', f"Expected summary, got {result['intent']}"
    assert result['confidence'] > 0.5

def test_classify_expression():
    result = classify("Show ACE2 expression by cell type")
    assert result['intent'] == 'expression', f"Expected expression, got {result['intent']}"
    assert result['gene'] == 'ACE2'
    assert result['confidence'] > 0.5

def test_classify_expression_chinese():
    result = classify("展示ACE2的表达比例，每个样本，每种细胞类型")
    assert result['intent'] == 'expression', f"Expected expression, got {result['intent']}"
    assert result['gene'] == 'ACE2'
    assert result['confidence'] > 0.5

def test_classify_marker():
    result = classify("Find marker genes for each cell type")
    assert result['intent'] == 'marker', f"Expected marker, got {result['intent']}"
    assert result['confidence'] > 0.5

def test_classify_deg():
    result = classify("DEG between Disease and Control")
    assert result['intent'] == 'deg', f"Expected deg, got {result['intent']}"
    assert result['confidence'] > 0.5

def test_classify_related_genes():
    result = classify("Find genes co-expressed with ACE2")
    assert result['intent'] == 'related_genes', f"Expected related_genes, got {result['intent']}"
    assert result['gene'] == 'ACE2'

def test_classify_trajectory():
    result = classify("PAGA trajectory inference analysis")
    assert result['intent'] == 'trajectory', f"Expected trajectory, got {result['intent']}"

def test_classify_unknown():
    result = classify("What is the meaning of life?")
    assert result['intent'] == 'unknown'
    assert result['confidence'] < 0.5

def test_classify_extracts_gene():
    result = classify("Show expression of VWF in Endothelial cells")
    assert result['gene'] == 'VWF'
    assert result['celltype'] == 'Endothelial'

def test_classify_per_sample_expression():
    result = classify("ACE2 expression ratio per sample per cell type grouped by Group")
    assert result['intent'] == 'expression'
    assert result['gene'] == 'ACE2'

def test_classify_pathway():
    result = classify("GO enrichment for my gene list ACE2, TMPRSS2")
    assert result['intent'] == 'pathway', f"Expected pathway, got {result['intent']}"

def test_classify_cell_communication():
    result = classify("Run cell communication analysis")
    assert result['intent'] == 'communication', f"Expected communication, got {result['intent']}"

if __name__ == '__main__':
    tests = [fn for fn in dir() if fn.startswith('test_')]
    passed = 0
    failed = 0
    for name in tests:
        try:
            globals()[name]()
            print(f'  ✅ {name}')
            passed += 1
        except AssertionError as e:
            print(f'  ❌ {name}: {e}')
            failed += 1
    print(f'\n{passed}/{passed+failed} passed')
    sys.exit(1 if failed else 0)
