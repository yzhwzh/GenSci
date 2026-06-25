"""Skill: pathway_enrichment"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='pathway_enrichment',
    description='[OmicOS] GSEA & pathway enrichment — run gene set enrichment analysis on a gene list using GO/KEGG/Reactome databases. Use when: you have a list of genes (e.g. DEGs, marker genes) and want to find enriched biological pathways.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene_list', type='string', description='Comma-separated list of gene symbols for enrichment'),
        ParamDef(name='organism', type='string', description='Organism: Human or Mouse (default: Human)', required=False),
        ParamDef(name='pathway_db', type='string', description='Pathway database: GO_Biological_Process, KEGG, Reactome (default: GO_Biological_Process)', required=False),
    ],
)
def pathway_enrichment(real_path: str, gene_list: str, organism: str = 'Human', pathway_db: str = 'GO_Biological_Process') -> dict:
    """Run pathway enrichment on a gene list (from OmicOS gsea-enrichment-analysis)."""
    import omicverse as ov
    adata = _read_adata(real_path, backed=True)
    genes = [g.strip() for g in gene_list.split(',') if g.strip()]
    found = [g for g in genes if g in adata.var_names]
    adata.file.close()
    if len(found) < 2:
        return {'error': f'Need at least 2 genes for enrichment. Found {len(found)} in dataset.'}
    try:
        ov.utils.download_pathway_database()
        pathways_dict = ov.utils.geneset_prepare(
            f'genesets/{pathway_db}_2021.txt',
            organism=organism,
        )
        enr = ov.bulk.geneset_enrichment(
            gene_list=found,
            pathways_dict=pathways_dict,
            organism=organism,
        )
        result_table = enr.head(20).to_dict('records') if hasattr(enr, 'head') else []
        result = {
            'genes_input': len(genes),
            'genes_found': len(found),
            'pathway_db': pathway_db,
            'organism': organism,
            'enriched_pathways': result_table,
        }
    except Exception as e:
        return {'error': f'Pathway enrichment failed: {str(e)}. The pathway database may need downloading first.'}
    return result


# ── Skill 10: gene_regulatory_network ─────────────────────────
