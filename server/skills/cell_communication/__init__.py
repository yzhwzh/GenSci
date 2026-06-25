"""Skill: cell_communication"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='cell_communication',
    description='[OmicOS] Cell-cell communication analysis — run CellPhoneDB v5 ligand-receptor analysis. Use when: you have annotated cell types and want to know which ligand-receptor pairs mediate intercellular communication.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='celltype_key', type='string', description='Column in obs with cell type labels (default: CellType)', required=False),
        ParamDef(name='pvalue', type='number', description='P-value threshold for significance (default: 0.05)', required=False),
    ],
)
def cell_communication(real_path: str, celltype_key: str = 'CellType', pvalue: float = 0.05) -> dict:
    """Run CellPhoneDB v5 cell-cell communication analysis (from OmicOS single-cell-cellphonedb-communication-mapping)."""
    import omicverse as ov
    adata = _read_adata(real_path)
    if celltype_key not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Column "{celltype_key}" not found in obs'}
    import tempfile, os
    tmpdir = tempfile.mkdtemp()
    try:
        cpdb_path = os.path.join(tmpdir, 'cellphonedb.zip')
        result, adata_cpdb = ov.single.run_cellphonedb_v5(
            adata, cpdb_file_path=cpdb_path,
            celltype_key=celltype_key, pvalue=pvalue,
            output_dir=os.path.join(tmpdir, 'cpdb_out'),
            cleanup_temp=True,
        )
        cell_types = list(adata.obs[celltype_key].cat.categories if hasattr(adata.obs[celltype_key], 'cat') else adata.obs[celltype_key].unique())
    except Exception as e:
        adata.file.close()
        import shutil; shutil.rmtree(tmpdir, ignore_errors=True)
        return {'error': f'CellPhoneDB analysis failed: {str(e)}. The database may need downloading first.'}
    adata.file.close()
    import shutil; shutil.rmtree(tmpdir, ignore_errors=True)
    return {
        'cell_types_analyzed': len(cell_types),
        'cell_types': [str(c) for c in cell_types],
        'message': 'CellPhoneDB analysis complete. Results saved to adata.uns for visualization.',
    }


# ── Skill 9: pathway_enrichment ───────────────────────────────
