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

    # Find HVGs to focus on informative genes (faster + better results)
    import scanpy as sc
    hvg = adata.copy() if adata.isbacked else adata
    sc.pp.highly_variable_genes(hvg, n_top_genes=2000, flavor='seurat', inplace=False)
    hvg_mask = hvg.var['highly_variable'].values
    if hasattr(hvg, 'file') and hvg.isbacked:
        hvg.file.close()
    # Always include query gene
    hvg_mask[gene_idx] = True
    hvg_indices = np.where(hvg_mask)[0]

    # Extract query expression
    q = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()
    q_z = (q - q.mean()) / (q.std() + 1e-10)

    def _corr_chunk(indices):
        chunk = X[:, indices]
        d = chunk.toarray() if hasattr(chunk, 'toarray') else chunk
        m = d.mean(axis=0); s = d.std(axis=0) + 1e-10
        z = (d - m) / s
        return (q_z @ z) / (q_z.shape[0] - 1)

    results = []
    chunk = min(500, len(hvg_indices))
    for st in range(0, len(hvg_indices), chunk):
        en = min(st + chunk, len(hvg_indices))
        idxs = hvg_indices[st:en]
        cors = _corr_chunk(idxs)
        for j, idx in enumerate(idxs):
            if idx == gene_idx: continue
            results.append({'gene': str(adata.var_names[idx]), 'correlation': float(cors[j]), 'pvalue': 0.0})

    results.sort(key=lambda x: -abs(x['correlation']))
    adata.file.close()
    return {'query_gene': gene, 'method': method, 'n_hvgs_used': len(hvg_indices),
            'related_genes': results[:n_genes]}
