"""Skill: find_related_genes"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='find_related_genes',
    description='Find genes that are co-expressed with a query gene based on expression correlation (Pearson or Spearman).',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name to find related genes for'),
        ParamDef(name='n_genes', type='integer', description='Number of top related genes to return', required=False),
        ParamDef(name='method', type='string', description='Correlation method', enum=['pearson', 'spearman'], required=False),
    ],
)
def find_related_genes(real_path: str, gene: str, n_genes: int = 20, method: str = 'pearson') -> dict:
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close()
        return {'error': f'Gene "{gene}" not found in dataset'}

    from scipy.stats import pearsonr, spearmanr
    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    gene_expr = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()

    corr_func = pearsonr if method == 'pearson' else spearmanr
    results = []
    for i in range(adata.n_vars):
        if i == gene_idx:
            continue
        other_expr = X[:, i].toarray().flatten() if hasattr(X, 'toarray') else X[:, i].flatten()
        corr, pval = corr_func(gene_expr, other_expr)
        results.append({
            'gene': str(adata.var_names[i]),
            'correlation': float(corr),
            'pvalue': float(pval),
        })

    results.sort(key=lambda x: -abs(x['correlation']))
    adata.file.close()
    return {
        'query_gene': gene,
        'method': method,
        'n_genes_analyzed': adata.n_vars - 1,
        'related_genes': results[:n_genes],
    }


# ═══════════════════════════════════════════════════════════════
# New skills adapted from OmicOS/OmicClaw agents
# ═══════════════════════════════════════════════════════════════


# ── Skill 7: aucell_pathway_scoring ───────────────────────────
