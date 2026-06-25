"""Skill: protein_interaction"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='protein_interaction',
    description='Query STRING protein-protein interaction network for a gene list. Find interaction partners, build PPI networks.',
    params=[
        ParamDef(name='genes', type='string', description='Comma-separated gene symbols'),
        ParamDef(name='species', type='string', description='Human or Mouse (default: Human)', required=False),
        ParamDef(name='min_score', type='number', description='Minimum confidence score 0-1 (default: 0.4)', required=False),
    ],
)
def protein_interaction(genes: str, species: str = 'Human', min_score: float = 0.4) -> dict:
    import omicverse as ov
    gene_list = [g.strip() for g in genes.split(',') if g.strip()][:20]
    try:
        result = ov.biocontext.query_string(','.join(gene_list), species, min_score)
        edges = str(result)[:1000] if result else 'No interactions found'
    except Exception as e:
        edges = f'STRING query: {str(e)[:200]}'
    return {'genes': gene_list, 'species': species, 'min_score': min_score, 'interactions': edges[:2000]}


# ── Skill 21: cell_fate_analysis ──────────────────────────────
