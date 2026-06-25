"""Skill: perturbation_analysis"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='perturbation_analysis',
    description='In-silico perturbation — compare cells with high vs low expression of a target gene to predict knockout/overexpression effects on cell state. Based on OmicVerse perturbation tutorials.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='target_gene', type='string', description='Gene to perturb'),
        ParamDef(name='perturbation_type', type='string', description='ko (knockout) or oe (overexpression) (default: ko)', required=False),
    ],
)
def perturbation_analysis(real_path: str, target_gene: str, perturbation_type: str = 'ko') -> dict:
    adata = _read_adata(real_path)
    if target_gene not in adata.var_names:
        adata.file.close(); return {'error': f'Gene "{target_gene}" not found'}
    import numpy as np; from scipy.stats import pearsonr
    idx = list(adata.var_names).index(target_gene)
    X = adata.X; ge = X[:, idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, idx].flatten()
    hi = ge > np.median(ge)
    # Find top genes differently expressed between high/low groups
    degs = []
    for i in range(min(5000, adata.n_vars)):
        if i == idx: continue
        xe = X[:, i].toarray().flatten() if hasattr(X, 'toarray') else X[:, i].flatten()
        try:
            from scipy.stats import ttest_ind
            s, p = ttest_ind(xe[hi], xe[~hi])
            degs.append({'gene': str(adata.var_names[i]), 'pvalue': float(p), 'mean_hi': float(xe[hi].mean()), 'mean_lo': float(xe[~hi].mean())})
        except: pass
    degs.sort(key=lambda x: x['pvalue'])
    adata.file.close()
    return {
        'target_gene': target_gene, 'perturbation': perturbation_type,
        'n_cells_high': int(hi.sum()), 'n_cells_low': int((~hi).sum()),
        'top_affected_genes': degs[:20],
        'note': 'High vs low expression comparison. For full in-silico KO, install scTenifoldKnk.',
    }


# ── Skill 16: statistical_analysis ────────────────────────────
