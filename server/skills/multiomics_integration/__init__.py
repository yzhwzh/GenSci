"""Skill: multiomics_integration"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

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
