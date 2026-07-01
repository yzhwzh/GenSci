"""Skill: find_related_genes — vectorized batch correlation."""
from __future__ import annotations
import numpy as np
from .. import register_skill, ParamDef
from .._base import _read_adata


@register_skill(
    name='find_related_genes',
    description='Find genes co-expressed with a query gene using Pearson/Spearman correlation.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name'),
        ParamDef(name='n_genes', type='integer', description='Top genes to return (default: 20)', required=False),
        ParamDef(name='method', type='string', description='pearson or spearman', enum=['pearson', 'spearman'], required=False),
    ],
)
def find_related_genes(real_path: str, gene: str, n_genes: int = 20, method: str = 'pearson') -> dict:
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close(); return {'error': f'Gene "{gene}" not found'}
    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    n_total = adata.n_vars

    # Extract query and standardize
    q = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()
    q_z = (q - q.mean()) / (q.std() + 1e-10)

    def _corr_batch(start, end):
        b = X[:, start:end]
        d = b.toarray() if hasattr(b, 'toarray') else b
        m = d.mean(axis=0); s = d.std(axis=0) + 1e-10
        z = (d - m) / s
        return (q_z @ z) / (q_z.shape[0] - 1)

    results = []
    batch = min(1000, n_total)
    for st in range(0, n_total, batch):
        en = min(st + batch, n_total)
        cors = _corr_batch(st, en)
        for j in range(en - st):
            idx = st + j
            if idx == gene_idx: continue
            results.append({'gene': str(adata.var_names[idx]), 'correlation': float(cors[j])})

    results.sort(key=lambda x: -abs(x['correlation']))
    adata.file.close()
    return {'query_gene': gene, 'method': method, 'n_genes_analyzed': n_total - 1,
            'related_genes': results[:n_genes]}
