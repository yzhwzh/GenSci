"""OV DEG analysis example — run via execute_python."""
import json, omicverse as ov, anndata, numpy as np

# _rp and adata are pre-loaded by execute_python
# adata has obs columns: Group (ILD/HD/SRC/Other), CellType, etc.

# Add _all column for global DEG
adata.obs['_all'] = 'all'
deg = ov.single.DEG(adata, condition='Group', ctrl_group='HD', test_group='ILD', method='wilcoxon')
deg.run(celltype_key='_all')

# Get results
res = deg.get_results()
top = res.head(20).to_dict('records') if hasattr(res, 'head') else []

print(json.dumps({
    'method': 'wilcoxon',
    'ctrl_group': 'HD',
    'test_group': 'ILD',
    'n_deg': len(top),
    'results': [{'gene': r.get('gene', ''), 'log2fc': float(r.get('log2fc', 0)),
                 'pval': float(r.get('pval', 1)), 'padj': float(r.get('padj', 1))} for r in top]
}, ensure_ascii=False))
