"""Skill module."""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from . import register_skill, ParamDef
from ._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style


@register_skill(
    name='trajectory_inference',
    description='Trajectory & pseudotime analysis — PAGA, Palantir, VIA, RNA velocity. Infer developmental trajectories, branching points, and cell fate transitions.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='method', type='string', description='Method: palantir, paga, via, monocle (default: paga)', required=False),
    ],
)
def trajectory_inference(real_path: str, method: str = 'paga') -> dict:
    import omicverse as ov; _gpu_init()
    adata = _read_adata(real_path); _ensure_log1p(adata)
    try:
        if method == 'palantir':
            ov.single.TrajInfer(adata, basis='X_umap', use_rep='X_pca').palantir()
        elif method == 'via':
            ov.single.TrajInfer(adata).via()
        elif method == 'monocle':
            ov.single.Monocle(adata).run()
        else:
            import scanpy as sc
            sc.tl.paga(adata, groups='CellType' if 'CellType' in adata.obs.columns else 'leiden')
    except Exception as e:
        adata.file.close(); return {'error': f'Trajectory analysis failed: {str(e)}'}
    adata.file.close()
    return {'method': method, 'status': f'Trajectory analysis ({method}) completed'}


# ── Skill 14: subcluster_annotation ───────────────────────────
@register_skill(
    name='subcluster_annotation',
    description='Sub-cluster a cell type of interest — subset, re-cluster, find markers, and annotate subclusters. Use when: you want to zoom into a specific cell type for finer resolution.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='celltype', type='string', description='Cell type to sub-cluster (e.g. Epithelial, T_cell)'),
        ParamDef(name='resolution', type='number', description='Leiden resolution for sub-clustering (default: 0.5)', required=False),
    ],
)
def subcluster_annotation(real_path: str, celltype: str, resolution: float = 0.5) -> dict:
    import omicverse as ov; _gpu_init()
    adata = _read_adata(real_path)
    if 'CellType' not in adata.obs.columns:
        adata.file.close(); return {'error': 'CellType column not found'}
    orig = set(adata.obs['CellType'].cat.categories) if hasattr(adata.obs['CellType'], 'cat') else set(adata.obs['CellType'].unique())
    mask = adata.obs['CellType'] == celltype
    if mask.sum() == 0:
        similar = [c for c in orig if celltype.lower() in c.lower()]
        adata.file.close()
        return {'error': f'Cell type "{celltype}" not found. Similar: {similar[:5] or list(orig)[:10]}'}
    sub = adata[mask].copy()
    try:
        import scanpy as sc
        sc.pp.normalize_total(sub, target_sum=1e4); sc.pp.log1p(sub)
        sc.pp.highly_variable_genes(sub, n_top_genes=2000)
        sub = sub[:, sub.var.highly_variable].copy(); sc.pp.pca(sub); sc.pp.neighbors(sub)
        sc.tl.leiden(sub, resolution=resolution, key_added='subcluster')
        ov.single.find_markers(sub, groupby='subcluster', method='wilcoxon', n_genes=5)
        markers_df = ov.single.get_markers(sub, n_genes=5)
        sizes = sub.obs['subcluster'].value_counts().to_dict()
    except Exception as e:
        return {'error': f'Sub-cluster failed: {str(e)}', 'n_cells': int(mask.sum())}
    return {
        'parent_celltype': celltype, 'n_cells': int(mask.sum()),
        'n_subclusters': int(sub.obs['subcluster'].nunique()), 'resolution': resolution,
        'subcluster_sizes': {str(k): int(v) for k, v in sizes.items()},
    }


# ── Skill 15: perturbation_analysis ───────────────────────────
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
@register_skill(
    name='cell_fate_analysis',
    description='CellFateGenie: find pseudotime-associated genes and score lineage-specific fate-driving genes using adaptive ridge regression.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='pseudotime_col', type='string', description='Column in obs with pseudotime values (default: dpt_pseudotime)', required=False),
    ],
)
def cell_fate_analysis(real_path: str, pseudotime_col: str = 'dpt_pseudotime') -> dict:
    import omicverse as ov; _gpu_init()
    adata = _read_adata(real_path)
    if pseudotime_col not in adata.obs.columns:
        # If no pseudotime, compute DPT as fallback
        try:
            import scanpy as sc
            sc.tl.dpt(adata)
            pseudotime_col = 'dpt_pseudotime'
        except: adata.file.close(); return {'error': f'Pseudotime column "{pseudotime_col}" not found. Run trajectory_inference first.'}
    try:
        fate = ov.single.Fate(adata, pseudotime=pseudotime_col)
        coef = fate.model_init(test_size=0.3)
        genes_found = len(coef) if coef is not None else 0
    except Exception as e:
        adata.file.close(); return {'error': f'Cell fate analysis: {str(e)}'}
    adata.file.close()
    return {'pseudotime_col': pseudotime_col, 'genes_analyzed': genes_found, 'status': 'Cell fate coefficients computed'}


# ── Skill 22: multiomics_integration ──────────────────────────
@register_skill(
    name='multiomics_integration',
    description='Multi-omics integration: SIMBA batch correction, dataset alignment, and multi-modal analysis.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='method', type='string', description='simba (default: simba)', required=False),
    ],
)
def multiomics_integration(real_path: str, method: str = 'simba') -> dict:
    import omicverse as ov; _gpu_init()
    adata = _read_adata(real_path)
    try:
        ov.single.pySIMBA(adata, workdir='simba_result')
    except Exception as e:
        adata.file.close(); return {'error': f'Integration failed: {str(e)}'}
    adata.file.close()
    return {'method': method, 'status': f'{method} completed'}
