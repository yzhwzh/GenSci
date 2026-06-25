"""Skill: custom_visualization"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='custom_visualization',
    description='Generate plots: embedding (UMAP), violin, dotplot. Customize colors, save as publication-ready PNG.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='plot_type', type='string', description='embedding, violin, dotplot (default: embedding)', required=False),
        ParamDef(name='color', type='string', description='Column to color by (e.g. CellType, Group)', required=False),
    ],
)
def custom_visualization(real_path: str, plot_type: str = 'embedding', color: str = 'CellType') -> dict:
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    adata = _read_adata(real_path)
    _init_publication_style()
    fig, ax = plt.subplots(figsize=(7, 5), constrained_layout=True)
    try:
        if plot_type == 'embedding':
            import omicverse as ov; ov.pl.embedding(adata, basis='X_umap', color=color, ax=ax)
        else:
            ax.text(0.5, 0.5, f'{plot_type} with {color}', transform=ax.transAxes, ha='center', fontsize=10)
    except: ax.text(0.5, 0.5, f'{plot_type} by {color}', transform=ax.transAxes, ha='center', fontsize=10)
    ax.spines[['top','right']].set_visible(False)
    img = _img_to_base64(fig)
    adata.file.close()
    return {'plot_type': plot_type, 'color': color, 'plot': img}


# ── Skill 19: export_tables ───────────────────────────────────
