"""Skill: gene_regulatory_network"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='gene_regulatory_network',
    description='[OmicOS] SCENIC gene regulatory network — infer TF→target gene networks, identify regulons, and score their activity. Use when: you want to understand which transcription factors regulate gene expression programs in your data.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='n_jobs', type='integer', description='Number of CPU workers (default: 4)', required=False),
    ],
)
def gene_regulatory_network(real_path: str, n_jobs: int = 4) -> dict:
    """Run SCENIC GRN analysis (from OmicOS single-scenic-grn)."""
    import omicverse as ov
    adata = _read_adata(real_path)
    import glob, os
    db_files = glob.glob('scenic_db/*.feather')
    motif_files = glob.glob('scenic_db/motifs-*.tbl')
    if not db_files or not motif_files:
        adata.file.close()
        return {
            'error': 'SCENIC databases not found. Download first:\n'
                     'mkdir scenic_db && cd scenic_db\n'
                     'wget https://resources.aertslab.org/cistarget/databases/homo_sapiens/hg38/refseq_r80/...',
            'help': 'See omicverse SCENIC tutorial for database download instructions.'
        }
    try:
        scenic = ov.single.SCENIC(adata, db_glob='scenic_db/*.feather', motif_path='scenic_db/motifs-*.tbl', n_jobs=n_jobs)
        edgelist = scenic.cal_grn(method='regdiffusion')
        result = {
            'n_tfs_analyzed': len(edgelist['TF'].unique()) if hasattr(edgelist, 'columns') else 0,
            'n_edges': len(edgelist),
            'message': 'GRN computed. Use scenic.cal_regulons() for regulon discovery.',
        }
        if hasattr(edgelist, 'head'):
            result['top_edges'] = edgelist.head(20).to_dict('records')
    except Exception as e:
        adata.file.close()
        return {'error': f'SCENIC analysis failed: {str(e)}'}
    adata.file.close()
    return result


# ── Skill 11: gene_annotation ─────────────────────────────────
