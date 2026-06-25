"""Skill: subcluster_annotation"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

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
