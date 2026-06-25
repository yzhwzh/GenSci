"""Skill: statistical_analysis"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='statistical_analysis',
    description='Statistical tests on obs columns or gene expression: t-test, Mann-Whitney U, ANOVA, correlation.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='test', type='string', description='ttest, mannwhitney, correlation (default: ttest)', required=False),
        ParamDef(name='group_a', type='string', description='First group', required=False),
        ParamDef(name='group_b', type='string', description='Second group', required=False),
        ParamDef(name='variable', type='string', description='Obs column or gene to test', required=False),
    ],
)
def statistical_analysis(real_path: str, test: str = 'ttest', group_a: str = '', group_b: str = '', variable: str = '') -> dict:
    from scipy import stats as sp_stats; import numpy as np
    adata = _read_adata(real_path, backed=True)
    if variable in adata.obs.columns and group_a and group_b and 'Group' in adata.obs.columns:
        a = adata.obs.loc[adata.obs['Group'] == group_a, variable].dropna()
        b = adata.obs.loc[adata.obs['Group'] == group_b, variable].dropna()
        if len(a) < 2 or len(b) < 2:
            adata.file.close(); return {'error': f'Need ≥2 samples per group: A={len(a)}, B={len(b)}'}
        if test == 'mannwhitney': s, p = sp_stats.mannwhitneyu(a, b)
        else: s, p = sp_stats.ttest_ind(a, b)
        adata.file.close()
        return {'test': test, 'variable': variable, 'group_a': group_a, 'group_b': group_b, 'n_a': len(a), 'n_b': len(b), 'mean_a': float(a.mean()), 'mean_b': float(b.mean()), 'statistic': float(s), 'pvalue': float(p)}
    elif variable in adata.var_names:
        idx = list(adata.var_names).index(variable)
        ex = adata.X[:, idx].toarray().flatten() if hasattr(adata.X, 'toarray') else adata.X[:, idx].flatten()
        adata.file.close()
        return {'gene': variable, 'mean': float(np.mean(ex)), 'std': float(np.std(ex)), 'pct_expressing': float(np.mean(ex > 0) * 100)}
    adata.file.close()
    return {'error': f'Variable "{variable}" not found in obs or var_names'}


# ── Skill 17: foundation_model ────────────────────────────────
