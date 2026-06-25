"""Skill: trajectory_inference"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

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
