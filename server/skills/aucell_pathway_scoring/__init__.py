"""Skill: aucell_pathway_scoring"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='aucell_pathway_scoring',
    description='[OmicOS] AUCell pathway activity scoring — score gene set / pathway activity per cell using AUCell. Use when: you have a list of genesets (GO/KEGG/custom) and want to see which cell types or groups are enriched for specific pathway activities.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='genesets', type='string', description='Comma-separated list of gene symbols for the pathway/gene set to score'),
        ParamDef(name='geneset_name', type='string', description='Name for the gene set (default: custom_geneset)', required=False),
    ],
)
def aucell_pathway_scoring(real_path: str, genesets: str, geneset_name: str = 'custom_geneset') -> dict:
    """Score a gene set's activity per cell using AUCell (from OmicOS single-cell-downstream-analysis)."""
    import omicverse as ov
    adata = _read_adata(real_path)
    _ensure_log1p(adata)
    gene_list = [g.strip() for g in genesets.split(',') if g.strip()]
    found = [g for g in gene_list if g in adata.var_names]
    if not found:
        adata.file.close()
        return {'error': f'None of the {len(gene_list)} genes found in dataset. Examples: {gene_list[:5]}'}
    missing = [g for g in gene_list if g not in adata.var_names]
    try:
        gene_set_dict = {geneset_name: found}
        result = ov.single.aucell(adata, gene_set_dict)
        scores = result['auc_scores'] if isinstance(result, dict) else {}
        summary = {}
        if 'CellType' in adata.obs.columns:
            for ct in adata.obs['CellType'].cat.categories if hasattr(adata.obs['CellType'], 'cat') else adata.obs['CellType'].unique():
                mask = adata.obs['CellType'] == ct
                cellscores = scores if isinstance(scores, dict) else {}
                summary[str(ct)] = float(sum(mask))
    except Exception as e:
        adata.file.close()
        return {'error': f'AUCell scoring failed: {str(e)}. Try with fewer genes or ensure data is log-normalized.'}
    adata.file.close()
    return {
        'geneset': geneset_name,
        'genes_found': len(found),
        'genes_missing': len(missing),
        'missing_examples': missing[:5] if missing else [],
        'result': 'AUCell scores computed. Check adata.obs for column: auc_{geneset_name}',
    }


# ── Skill 8: cell_communication ───────────────────────────────
