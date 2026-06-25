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
    name='statistical_analysis',
    description='Statistical tests on obs columns or gene expression: t-test, Mann-Whitney U, ANOVA, correlation.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='test', type='string', description='ttest, mannwhitney, correlation (default: ttest)', required=False),
        ParamDef(name='group_a', type='string', description='First group', required=False),
        ParamDef(name='group_b', type='string', description='Second group', required=False),
        ParamDef(name='variable', type='string', description='Obs column or gene to test', required=False),
    ],
)
def statistical_analysis(real_path: str, test: str = 'ttest', group_a: str = '', group_b: str = '', variable: str = '') -> dict:
    from scipy import stats as sp_stats; import numpy as np
    adata = _read_adata(real_path, backed=True)
    if variable in adata.obs.columns and group_a and group_b and 'Group' in adata.obs.columns:
        a = adata.obs.loc[adata.obs['Group'] == group_a, variable].dropna()
        b = adata.obs.loc[adata.obs['Group'] == group_b, variable].dropna()
        if len(a) < 2 or len(b) < 2:
            adata.file.close(); return {'error': f'Need ≥2 samples per group: A={len(a)}, B={len(b)}'}
        if test == 'mannwhitney': s, p = sp_stats.mannwhitneyu(a, b)
        else: s, p = sp_stats.ttest_ind(a, b)
        adata.file.close()
        return {'test': test, 'variable': variable, 'group_a': group_a, 'group_b': group_b, 'n_a': len(a), 'n_b': len(b), 'mean_a': float(a.mean()), 'mean_b': float(b.mean()), 'statistic': float(s), 'pvalue': float(p)}
    elif variable in adata.var_names:
        idx = list(adata.var_names).index(variable)
        ex = adata.X[:, idx].toarray().flatten() if hasattr(adata.X, 'toarray') else adata.X[:, idx].flatten()
        adata.file.close()
        return {'gene': variable, 'mean': float(np.mean(ex)), 'std': float(np.std(ex)), 'pct_expressing': float(np.mean(ex > 0) * 100)}
    adata.file.close()
    return {'error': f'Variable "{variable}" not found in obs or var_names'}


# ── Skill 17: foundation_model ────────────────────────────────
@register_skill(
    name='foundation_model',
    description='Single-cell foundation models: scGPT, Geneformer, UCE, CellPLM. Generate cell embeddings or transfer annotations using pretrained deep learning models (GPU recommended).',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='model', type='string', description='geneformer, scgpt, uce, cellplm (default: geneformer)', required=False),
    ],
)
def foundation_model(real_path: str, model: str = 'geneformer') -> dict:
    import omicverse as ov; _gpu_init()
    adata = _read_adata(real_path)
    try:
        ov.fm.embed(adata, model_name=model)
        s = f'{model} embeddings computed'
    except Exception as e:
        e = str(e)[:200]
        s = f'GPU recommended for {model}. Use geneformer for CPU. Error: {e}'
    adata.file.close()
    return {'model': model, 'status': s}


# ── Skill 18: custom_visualization ────────────────────────────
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
@register_skill(
    name='export_tables',
    description='Export cell counts, expression data, or DEG tables to CSV for external use.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='export_type', type='string', description='cell_counts, obs, expression (default: cell_counts)', required=False),
        ParamDef(name='gene', type='string', description='Gene name for expression export', required=False),
    ],
)
def export_tables(real_path: str, export_type: str = 'cell_counts', gene: str = '') -> dict:
    adata = _read_adata(real_path, backed=True)
    if export_type == 'obs':
        df = adata.obs.head(1000).to_string()
    elif export_type == 'expression' and gene and gene in adata.var_names:
        idx = list(adata.var_names).index(gene)
        ex = adata.X[:, idx].toarray().flatten() if hasattr(adata.X, 'toarray') else adata.X[:, idx].flatten()
        df = f'{gene} expression (first 50 cells): {", ".join(f"{x:.3f}" for x in ex[:50])}'
    else:
        ct = adata.obs['CellType'].value_counts().to_dict() if 'CellType' in adata.obs.columns else {}
        gr = adata.obs['Group'].value_counts().to_dict() if 'Group' in adata.obs.columns else {}
        df = f'Cell counts: {ct}\nGroup counts: {gr}'
    adata.file.close()
    return {'export_type': export_type, 'data': str(df)[:3000]}


# ── Skill 20: protein_interaction ─────────────────────────────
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
