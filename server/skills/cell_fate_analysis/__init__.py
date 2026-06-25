"""Skill: cell_fate_analysis"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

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
