"""Skill: find_marker_genes"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

def _ensure_log1p(adata):
    """Ensure log1p metadata is set for OmicVerse compatibility."""
    import anndata
    if 'log1p' not in adata.uns or 'base' not in adata.uns.get('log1p', {}):
        adata.uns['log1p'] = {'base': None}


@register_skill(
    name='find_marker_genes',
    description='Find marker genes for each cell type or cluster group using COSG or Wilcoxon test.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='groupby', type='string', description='Column in obs to group by (e.g. CellType)', required=False),
        ParamDef(name='method', type='string', description='Method: cosg, wilcoxon, t-test', enum=['cosg', 'wilcoxon', 't-test'], required=False),
        ParamDef(name='n_genes', type='integer', description='Number of top marker genes per group', required=False),
    ],
)
def find_marker_genes(real_path: str, groupby: str = 'CellType', method: str = 'cosg', n_genes: int = 10) -> dict:
    import omicverse as ov

    adata = _read_adata(real_path)
    if groupby not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Column "{groupby}" not found in obs. Available: {list(adata.obs.columns)}'}
    _ensure_log1p(adata)
    try:
        ov.single.find_markers(adata, groupby=groupby, method=method, n_genes=n_genes)
    except Exception as e:
        # Fall back to wilcoxon if cosg fails
        if method == 'cosg':
            try:
                ov.single.find_markers(adata, groupby=groupby, method='wilcoxon', n_genes=n_genes)
            except Exception as e2:
                adata.file.close()
                return {'error': f'Marker gene analysis failed (cosg: {str(e)}, wilcoxon: {str(e2)})'}
        else:
            adata.file.close()
            return {'error': f'Marker gene analysis failed: {str(e)}'}
    markers = ov.single.get_markers(adata, n_genes=n_genes)
    adata.file.close()
    result = {'method': method, 'groupby': groupby, 'markers': {}}
    if hasattr(markers, 'to_dict'):
        markers_dict = markers.to_dict()
        for key, val in markers_dict.items():
            if isinstance(val, dict):
                result['markers'][key] = {
                    str(k): float(v) if isinstance(v, (np.floating,))
                    else int(v) if isinstance(v, (np.integer,))
                    else v
                    for k, v in val.items()
                }
            else:
                result['markers'][key] = val
    return result


# ── Skill 5: differential_expression ─────────────────────────────
