"""Skill: differential_expression"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style


def _match_name(name: str, candidates: list[str]) -> str | None:
    nl = name.lower()
    for c in candidates:
        cl = str(c).lower()
        if cl == nl or cl.startswith(nl) or nl.startswith(cl):
            return str(c)
    return None


@register_skill(
    name='differential_expression',
    description='DEG between two groups (e.g. Disease vs Control) using Wilcoxon. Shows available groups if not found.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='condition', type='string', description='Column in obs (e.g. Group)'),
        ParamDef(name='ctrl_group', type='string', description='Control group name'),
        ParamDef(name='test_group', type='string', description='Test group name'),
        ParamDef(name='method', type='string', description='wilcoxon or t-test', enum=['wilcoxon', 't-test'], required=False),
        ParamDef(name='celltype', type='string', description='Restrict to cell type', required=False),
    ],
)
def differential_expression(real_path: str, condition: str, ctrl_group: str, test_group: str,
                            method: str = 'wilcoxon', celltype: str | None = None) -> dict:
    import omicverse as ov
    adata = _read_adata(real_path)
    if condition not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Column "{condition}" not found. Available: {list(adata.obs.columns[:20])}'}
    available = [str(x) for x in adata.obs[condition].unique()]
    ctrl_group = _match_name(ctrl_group, available) or ctrl_group
    test_group = _match_name(test_group, available) or test_group
    if ctrl_group not in available:
        adata.file.close()
        return {'status': 'need_input', 'message': f'Available groups: {available}. Which two would you like to compare?',
                'available_groups': available, 'condition_col': condition}
    if test_group not in available:
        adata.file.close()
        return {'status': 'need_input', 'message': f'Available groups: {available}. Which two would you like to compare?',
                'available_groups': available, 'condition_col': condition}
    _ensure_log1p(adata)
    deg = ov.single.DEG(adata, condition=condition, ctrl_group=ctrl_group, test_group=test_group, method=method)
    # OV requires celltype_key to be a valid column. Use _all to run on all cells.
    has_ct = celltype and 'CellType' in adata.obs.columns
    if not has_ct and '_all' not in adata.obs.columns:
        adata.obs['_all'] = 'all'
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor() as ex:
        fut = ex.submit(deg.run,
                        celltype_key='CellType' if has_ct else '_all',
                        celltype_group=[celltype] if has_ct else None)
        try:
            fut.result(timeout=120)
        except concurrent.futures.TimeoutError:
            adata.file.close()
            return {'error': 'DEG analysis timed out (>120s). Try specifying a cell type or use a smaller comparison.'}
    result = {'condition': condition, 'ctrl_group': ctrl_group, 'test_group': test_group,
              'method': method, 'celltype': celltype or 'all', 'degs': []}
    if hasattr(deg, 'result') and deg.result is not None:
        df = deg.result
        if hasattr(df, 'head'):
            for r in df.head(50).to_dict('records'):
                result['degs'].append({
                    'gene': str(r.get('gene', r.get('index', ''))),
                    'log2fc': float(r.get('log2fc', r.get('log2FoldChange', 0))),
                    'pvalue': float(r.get('pvalue', r.get('pval', 1))),
                    'padj': float(r.get('padj', r.get('qvalue', r.get('padj', 1)))),
                })
    adata.file.close()
    return result
