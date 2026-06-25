"""Skill: differential_expression"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='differential_expression',
    description='Perform differential expression analysis between two groups (e.g. Disease vs Control) using Wilcoxon or t-test.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='condition', type='string', description='Column in obs that defines the condition (e.g. Group)'),
        ParamDef(name='ctrl_group', type='string', description='Control group name'),
        ParamDef(name='test_group', type='string', description='Test group name'),
        ParamDef(name='method', type='string', description='Statistical method', enum=['wilcoxon', 't-test'], required=False),
        ParamDef(name='celltype', type='string', description='Optional: restrict to a specific cell type', required=False),
    ],
)
def differential_expression(real_path: str, condition: str, ctrl_group: str, test_group: str, method: str = 'wilcoxon', celltype: str | None = None) -> dict:
    import omicverse as ov
    adata = _read_adata(real_path)
    if condition not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Condition column "{condition}" not found'}
    if ctrl_group not in adata.obs[condition].unique():
        adata.file.close()
        return {'error': f'Control group "{ctrl_group}" not found in {condition}'}
    if test_group not in adata.obs[condition].unique():
        adata.file.close()
        return {'error': f'Test group "{test_group}" not found in {condition}'}

    _ensure_log1p(adata)
    deg = ov.single.DEG(adata, condition=condition, ctrl_group=ctrl_group, test_group=test_group, method=method)

    if celltype and 'CellType' in adata.obs.columns:
        deg.run(celltype_key='CellType', celltype_group=[celltype])
    else:
        deg.run(celltype_key='CellType' if 'CellType' in adata.obs.columns else None, celltype_group=None)

    result = {
        'condition': condition,
        'ctrl_group': ctrl_group,
        'test_group': test_group,
        'method': method,
        'celltype': celltype if celltype and 'CellType' in adata.obs.columns else 'all',
        'degs': [],
    }
    if hasattr(deg, 'result') and deg.result is not None:
        df = deg.result
        if hasattr(df, 'to_dict'):
            records = df.head(50).to_dict('records') if hasattr(df, 'head') else []
            for r in records:
                result['degs'].append({
                    'gene': str(r.get('gene', r.get('index', ''))),
                    'log2fc': float(r.get('log2fc', r.get('log2FoldChange', 0))),
                    'pvalue': float(r.get('pvalue', r.get('pval', 1))),
                    'padj': float(r.get('padj', r.get('qvalue', r.get('padj', 1)))),
                })
    adata.file.close()
    return result


# ── Skill 6: find_related_genes ──────────────────────────────────
