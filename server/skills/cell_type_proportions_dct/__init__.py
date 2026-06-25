"""Skill: cell_type_proportions_dct"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='cell_type_proportions_dct',
    description='[OmicOS] Differential cell-type abundance — test if cell type proportions differ between conditions using scCODA or Milo. Use when: you want to know if certain cell types are enriched or depleted in Disease vs Control.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='condition', type='string', description='Column in obs for the condition (e.g. Group)'),
        ParamDef(name='ctrl_group', type='string', description='Control group name'),
        ParamDef(name='test_group', type='string', description='Test group name'),
        ParamDef(name='celltype_key', type='string', description='Column with cell type labels (default: CellType)', required=False),
    ],
)
def cell_type_proportions_dct(real_path: str, condition: str, ctrl_group: str, test_group: str, celltype_key: str = 'CellType') -> dict:
    """Run differential cell-type abundance testing (from OmicOS single-cell-downstream-analysis DCT)."""
    import omicverse as ov
    adata = _read_adata(real_path)
    _ensure_log1p(adata)
    if condition not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Condition column "{condition}" not found'}
    if celltype_key not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Cell type column "{celltype_key}" not found'}
    try:
        dct = ov.single.DCT(adata, condition=condition, ctrl_group=ctrl_group, test_group=test_group, cell_type_key=celltype_key)
        dct.run()
        result = {
            'condition': condition,
            'ctrl_group': ctrl_group,
            'test_group': test_group,
            'celltype_key': celltype_key,
            'message': 'DCT analysis complete. Results stored in DCT object.',
        }
    except Exception as e:
        adata.file.close()
        return {'error': f'DCT analysis failed: {str(e)}'}
    adata.file.close()
    return result


# ═══════════════════════════════════════════════════════════════
# Batch 2: 13 new skills from OmicVerse (GPU-enabled)
# ═══════════════════════════════════════════════════════════════

def _gpu_init():
    import omicverse as ov
    try: ov.settings.cpu_gpu_mixed_init()
    except Exception: pass


# ── Skill 13: trajectory_inference ────────────────────────────
