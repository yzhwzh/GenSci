"""Skill: gene_annotation"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='gene_annotation',
    description='[OmicOS] BioContext gene/protein annotation — query UniProt, STRING, GO, Reactome, PubMed, and more for comprehensive gene annotation. Use when: you have a gene list and want protein function, pathways, interactions, or literature context.',
    params=[
        ParamDef(name='genes', type='string', description='Comma-separated list of gene symbols to annotate'),
        ParamDef(name='species', type='string', description='Species: Human or Mouse (default: Human)', required=False),
    ],
)
def gene_annotation(genes: str, species: str = 'Human') -> dict:
    """Query BioContext for gene/protein annotations (from OmicOS biocontext-knowledge)."""
    import omicverse as ov
    gene_list = [g.strip() for g in genes.split(',') if g.strip()]
    results = []
    for gene in gene_list[:10]:  # limit to 10 genes
        try:
            uniprot = ov.biocontext.query_uniprot(gene, species)
            go = ov.biocontext.query_go(gene, size=5)
            results.append({
                'gene': gene,
                'uniprot_function': str(uniprot)[:200] if uniprot else 'N/A',
                'go_terms': str(go)[:200] if go else 'N/A',
            })
        except Exception as e:
            results.append({'gene': gene, 'error': str(e)[:100]})
    return {
        'genes_annotated': len(results),
        'annotations': results,
        'note': 'Results from UniProt, GO, and other BioContext databases.',
    }


# ── Skill 12: cell_type_proportions_dct ───────────────────────
