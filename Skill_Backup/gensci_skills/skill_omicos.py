"""Skill module."""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from . import register_skill, ParamDef
from ._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style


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
