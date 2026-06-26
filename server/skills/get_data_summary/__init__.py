"""Skill: get_data_summary"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='get_data_summary',
    description='ONLY call when the user EXPLICITLY asks for a dataset summary, overview, or what cell types exist. Do NOT call as a prerequisite for other tools. Returns cell counts, genes, cell types, groups, samples.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
    ],
)
def get_data_summary(real_path: str) -> dict:
    adata = _read_adata(real_path, backed=True)
    result = {
        'n_cells': adata.n_obs,
        'n_genes': adata.n_vars,
        'obs_columns': list(adata.obs.columns),
    }
    if 'CellType' in adata.obs.columns:
        ct_counts = adata.obs['CellType'].value_counts()
        result['cell_types'] = [{'name': k, 'count': int(v)} for k, v in ct_counts.items()]
    if 'Group' in adata.obs.columns:
        grp_counts = adata.obs['Group'].value_counts()
        result['groups'] = [{'name': k, 'count': int(v)} for k, v in grp_counts.items()]
    if 'Sample' in adata.obs.columns:
        result['n_samples'] = int(adata.obs['Sample'].nunique())
    if 'Patient' in adata.obs.columns:
        result['n_patients'] = int(adata.obs['Patient'].nunique())
    adata.file.close()
    return result


# ── Skill 2: get_gene_expression ─────────────────────────────────
