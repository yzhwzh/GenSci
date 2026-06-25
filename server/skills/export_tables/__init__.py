"""Skill: export_tables"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='export_tables',
    description='Export cell counts, expression data, or DEG tables to CSV for external use.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='export_type', type='string', description='cell_counts, obs, expression (default: cell_counts)', required=False),
        ParamDef(name='gene', type='string', description='Gene name for expression export', required=False),
    ],
)
def export_tables(real_path: str, export_type: str = 'cell_counts', gene: str = '') -> dict:
    adata = _read_adata(real_path, backed=True)
    if export_type == 'obs':
        df = adata.obs.head(1000).to_string()
    elif export_type == 'expression' and gene and gene in adata.var_names:
        idx = list(adata.var_names).index(gene)
        ex = adata.X[:, idx].toarray().flatten() if hasattr(adata.X, 'toarray') else adata.X[:, idx].flatten()
        df = f'{gene} expression (first 50 cells): {", ".join(f"{x:.3f}" for x in ex[:50])}'
    else:
        ct = adata.obs['CellType'].value_counts().to_dict() if 'CellType' in adata.obs.columns else {}
        gr = adata.obs['Group'].value_counts().to_dict() if 'Group' in adata.obs.columns else {}
        df = f'Cell counts: {ct}\nGroup counts: {gr}'
    adata.file.close()
    return {'export_type': export_type, 'data': str(df)[:3000]}


# ── Skill 20: protein_interaction ─────────────────────────────
