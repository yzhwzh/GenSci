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
    name='get_data_summary',
    description='Get a comprehensive summary of the single-cell dataset: number of cells, genes, cell types, groups, samples, patients, and available obs columns.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
    ],
)
def get_data_summary(real_path: str) -> dict:
    adata = _read_adata(real_path, backed=True)
    result = {
        'n_cells': adata.n_obs,
        'n_genes': adata.n_vars,
        'obs_columns': list(adata.obs.columns),
    }
    if 'CellType' in adata.obs.columns:
        ct_counts = adata.obs['CellType'].value_counts()
        result['cell_types'] = [{'name': k, 'count': int(v)} for k, v in ct_counts.items()]
    if 'Group' in adata.obs.columns:
        grp_counts = adata.obs['Group'].value_counts()
        result['groups'] = [{'name': k, 'count': int(v)} for k, v in grp_counts.items()]
    if 'Sample' in adata.obs.columns:
        result['n_samples'] = int(adata.obs['Sample'].nunique())
    if 'Patient' in adata.obs.columns:
        result['n_patients'] = int(adata.obs['Patient'].nunique())
    adata.file.close()
    return result


# ── Skill 2: get_gene_expression ─────────────────────────────────
@register_skill(
    name='get_gene_expression',
    description='Get expression of a gene. group_by can be CellType, Group, Sample, any obs column, or comma-separated like "Sample,CellType" for per-sample boxplot colored by cell type. Use "both" for CellType+Group grouped bar. Add min_cells to filter small groups.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name'),
        ParamDef(name='group_by', type='string', description='Grouping: CellType (default), Group, Sample, both, or any obs column', required=False),
        ParamDef(name='min_cells', type='integer', description='Minimum cells per group to include (default: 0)', required=False),
    ],
)
def get_gene_expression(real_path: str, gene: str, group_by: str = 'CellType', min_cells: int = 0) -> dict:
    """Gene expression with publication-quality grouped bar chart when group_by='both'."""
    import seaborn as sns
    import pandas as pd
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close(); return {'error': f'Gene "{gene}" not found'}

    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    expr = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()
    result: dict = {'gene': gene, 'groups': []}
    has_ct = 'CellType' in adata.obs.columns
    has_grp = 'Group' in adata.obs.columns

    # Case 1: group_by='both' → grouped bar chart (CellType x-axis, Group hue)
    if group_by == 'both' and has_ct and has_grp:
        rows = []
        ct_cats = adata.obs['CellType'].cat.categories if hasattr(adata.obs['CellType'], 'cat') else sorted(adata.obs['CellType'].unique())
        grp_cats = adata.obs['Group'].cat.categories if hasattr(adata.obs['Group'], 'cat') else sorted(adata.obs['Group'].unique())
        for ct in ct_cats:
            for grp in grp_cats:
                mask = (adata.obs['CellType'] == ct) & (adata.obs['Group'] == grp)
                n = mask.sum()
                if n == 0: continue
                sub = expr[mask.values]
                rows.append({'CellType': str(ct), 'Group': str(grp), 'Mean Expression': float(np.mean(sub)),
                             'Expression %': float(np.mean(sub > 0) * 100), 'n_cells': int(n)})
        df = pd.DataFrame(rows)
        result['groups'] = rows

        # Publication-quality grouped bar plot (light-figure-drawing style)
        _init_publication_style()
        fig, ax = plt.subplots(figsize=(max(5, len(ct_cats) * 0.8), 4.5))
        palette = sns.color_palette('Set2', n_colors=len(grp_cats))
        bar_width = 0.8 / len(grp_cats)
        for i, grp in enumerate(grp_cats):
            grp_data = df[df['Group'] == grp]
            x_pos = range(len(grp_data))
            offsets = [p + (i - len(grp_cats)/2 + 0.5) * bar_width for p in x_pos]
            ax.bar(offsets, grp_data['Mean Expression'], width=bar_width * 0.9,
                   label=str(grp), color=palette[i], edgecolor='white', linewidth=0.5)
        ax.set_xticks(range(len(df['CellType'].unique())))
        ax.set_xticklabels([str(c) for c in df['CellType'].unique()], rotation=35, ha='right', fontsize=9)
        ax.set_ylabel('Mean Expression', fontsize=11)
        ax.set_title(f'{gene} expression by CellType and Group', fontsize=12, fontweight='bold')
        ax.legend(fontsize=8, frameon=True, facecolor='white', edgecolor='lightgray')
        sns.despine(top=True, right=True)
        plt.tight_layout()
        result['plot'] = _img_to_base64(fig)
        adata.file.close()
        return result

    # Case 2: "Sample,CellType" — per-Sample x CellType boxplot (matches Per-Sample BoxPlot tab)
    if ',' in group_by and 'Sample' in group_by and 'CellType' in group_by:
        if 'Sample' not in adata.obs.columns or 'CellType' not in adata.obs.columns:
            adata.file.close(); return {'error': 'Sample and CellType columns required'}
        has_grp_local = 'Group' in adata.obs.columns
        _init_publication_style()
        # Per sample: aggregate expression per sample x cell type, then boxplot per cell type with Group hue
        import warnings; warnings.filterwarnings('ignore', category=UserWarning)
        agg_rows = []
        for samp in adata.obs['Sample'].unique():
            smask = adata.obs['Sample'] == samp
            if smask.sum() < (min_cells if min_cells > 0 else 1): continue
            for ct in adata.obs.loc[smask, 'CellType'].unique():
                ctmask = smask & (adata.obs['CellType'] == ct)
                n = ctmask.sum()
                if n < 3: continue
                sub_expr = expr[ctmask.values]
                grp = str(adata.obs.loc[ctmask, 'Group'].iloc[0]) if has_grp_local else ''
                agg_rows.append({'CellType': str(ct), 'Sample': str(samp),
                                 'MeanExpression': float(np.mean(sub_expr)),
                                 'ExpressionPct': float(np.mean(sub_expr > 0) * 100),
                                 'Group': grp})
        if not agg_rows:
            adata.file.close(); return {'error': 'No valid sample×celltype combinations after filtering'}
        df = pd.DataFrame(agg_rows)
        ct_order = sorted(df['CellType'].unique())
        grp_order = sorted(df['Group'].unique()) if has_grp_local else []
        fig, ax = plt.subplots(figsize=(max(5, len(ct_order) * 0.6), 4.5))
        palette = sns.color_palette('Set2', n_colors=max(2, len(grp_order)))
        if has_grp_local and len(grp_order) > 1:
            sns.boxplot(data=df, x='CellType', y='MeanExpression', hue='Group',
                        order=ct_order, hue_order=grp_order, palette=palette, ax=ax,
                        showfliers=False, fill=False, linewidth=1.0)
            sns.stripplot(data=df, x='CellType', y='MeanExpression', hue='Group',
                          order=ct_order, hue_order=grp_order, palette=palette, ax=ax,
                          size=4, dodge=True, legend=False)
            ax.legend(fontsize=7, frameon=True, facecolor='white', edgecolor='lightgray')
        else:
            sns.boxplot(data=df, x='CellType', y='MeanExpression', ax=ax,
                        color='steelblue', showfliers=False, linewidth=1.0)
            sns.stripplot(data=df, x='CellType', y='MeanExpression', ax=ax,
                          color='steelblue', size=4, dodge=False)
        ax.set_xticklabels(ax.get_xticklabels(), rotation=35, ha='right', fontsize=8)
        ax.set_ylabel('Mean Expression', fontsize=10, weight='bold')
        ax.set_title(f'{gene} — per sample per cell type', fontsize=11, fontweight='bold')
        ax.spines[['top','right']].set_visible(False)
        plt.tight_layout()
        result['plot'] = _img_to_base64(fig)
        result['group_by'] = group_by
        result['n_samples'] = df['Sample'].nunique()
        result['n_celltypes'] = len(ct_order)
        adata.file.close()
        return result

    # Case 3: per-sample boxplot
    if group_by == 'sample':
        if 'Sample' not in adata.obs.columns:
            adata.file.close(); return {'error': 'Sample column not found in dataset'}
        has_grp_local = 'Group' in adata.obs.columns
        samples = adata.obs['Sample'].unique()
        # Filter samples by min_cells
        valid_samples = []
        for samp in samples:
            mask = adata.obs['Sample'] == samp
            if mask.sum() >= (min_cells if min_cells > 0 else 1):
                valid_samples.append(samp)
        if not valid_samples:
            adata.file.close(); return {'error': 'No samples with >10 cells found'}
        sample_order = sorted(valid_samples) if has_grp_local else sorted(valid_samples)
        _init_publication_style()
        fig, ax = plt.subplots(figsize=(max(5, len(sample_order) * 0.35), 4.5))
        data_rows = []
        for samp in sample_order:
            mask = adata.obs['Sample'] == samp
            sub = expr[mask.values]
            grp_label = str(adata.obs.loc[mask, 'Group'].iloc[0]) if has_grp_local else ''
            for val in sub:
                data_rows.append({'Sample': str(samp), 'Expression': float(val), 'Group': grp_label})
        df_box = pd.DataFrame(data_rows)
        if has_grp_local:
            sns.boxplot(data=df_box, x='Sample', y='Expression', hue='Group', ax=ax,
                        palette='Set2', linewidth=0.8, fliersize=2)
            ax.legend(fontsize=7, frameon=True, facecolor='white', edgecolor='lightgray')
        else:
            sns.boxplot(data=df_box, x='Sample', y='Expression', ax=ax,
                        color='steelblue', linewidth=0.8, fliersize=2)
        # Label x-axis with sample + cell count
        sample_labels = []
        for samp in sample_order:
            nc = int((adata.obs['Sample'] == samp).sum())
            sample_labels.append(f'{samp}\n(n={nc})')
        ax.set_xticklabels(sample_labels, rotation=45, ha='right', fontsize=7)
        ax.set_ylabel(f'{gene} Expression', fontsize=10)
        min_str = f' (min {min_cells} cells/sample)' if min_cells > 0 else ''
        ax.set_title(f'{gene} per-sample expression{min_str}', fontsize=11, fontweight='bold')
        ax.axhline(y=0, color='gray', linewidth=0.5, linestyle='--', alpha=0.5)
        sns.despine(top=True, right=True)
        plt.tight_layout()
        result['plot'] = _img_to_base64(fig)
        result['group_by'] = 'sample'
        result['n_samples'] = len(sample_order)
        result['samples_excluded'] = len(samples) - len(valid_samples)
        adata.file.close()
        return result

    # Case 3: single grouping
    col = group_by if group_by in ['CellType', 'Group'] and group_by in adata.obs.columns else ('CellType' if has_ct else ('Group' if has_grp else None))
    if not col:
        result.update({'global_mean': float(np.mean(expr)), 'global_pct': float(np.mean(expr > 0) * 100)})
        adata.file.close()
        return result

    cats = adata.obs[col].cat.categories if hasattr(adata.obs[col], 'cat') else sorted(adata.obs[col].unique())
    for cat in cats:
        mask = adata.obs[col] == cat
        if mask.sum() == 0: continue
        sub = expr[mask.values]
        result['groups'].append({'group_by': col, 'group': str(cat), 'n_cells': int(mask.sum()),
                                 'mean_expression': float(np.mean(sub)), 'expression_pct': float(np.mean(sub > 0) * 100)})

    # Publication-quality bar chart (light-figure-drawing style)
    _init_publication_style()
    fig, ax = plt.subplots(figsize=(max(4, len(cats) * 0.6), 4))
    labels = [g['group'] for g in result['groups']]
    means = [g['mean_expression'] for g in result['groups']]
    palette = sns.color_palette('husl', n_colors=len(labels))
    bars = ax.bar(range(len(labels)), means, color=palette, edgecolor='white', linewidth=0.5, width=0.7)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=35, ha='right', fontsize=9)
    ax.set_ylabel('Mean Expression', fontsize=11)
    ax.set_title(f'{gene} expression by {col}', fontsize=12, fontweight='bold')
    # Add value labels on bars
    for bar, v in zip(bars, means):
        if v > 0: ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(), f'{v:.2f}',
                          ha='center', va='bottom', fontsize=7, color='dimgray')
    sns.despine(top=True, right=True)
    plt.tight_layout()
    result['plot'] = _img_to_base64(fig)
    adata.file.close()
    return result


# ── Skill 4: find_marker_genes ──────────────────────────────────
@register_skill(
    name='find_marker_genes',
    description='Find marker genes for each cell type or cluster group using COSG or Wilcoxon test.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='groupby', type='string', description='Column in obs to group by (e.g. CellType)', required=False),
        ParamDef(name='method', type='string', description='Method: cosg, wilcoxon, t-test', enum=['cosg', 'wilcoxon', 't-test'], required=False),
        ParamDef(name='n_genes', type='integer', description='Number of top marker genes per group', required=False),
    ],
)
def _ensure_log1p(adata):
    """Ensure log1p metadata is set for OmicVerse compatibility."""
    import anndata
    if 'log1p' not in adata.uns or 'base' not in adata.uns.get('log1p', {}):
        adata.uns['log1p'] = {'base': None}


def find_marker_genes(real_path: str, groupby: str = 'CellType', method: str = 'cosg', n_genes: int = 10) -> dict:
    import omicverse as ov
    adata = _read_adata(real_path)
    if groupby not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Column "{groupby}" not found in obs. Available: {list(adata.obs.columns)}'}
    _ensure_log1p(adata)
    try:
        ov.single.find_markers(adata, groupby=groupby, method=method, n_genes=n_genes)
    except Exception as e:
        # Fall back to wilcoxon if cosg fails
        if method == 'cosg':
            try:
                ov.single.find_markers(adata, groupby=groupby, method='wilcoxon', n_genes=n_genes)
            except Exception as e2:
                adata.file.close()
                return {'error': f'Marker gene analysis failed (cosg: {str(e)}, wilcoxon: {str(e2)})'}
        else:
            adata.file.close()
            return {'error': f'Marker gene analysis failed: {str(e)}'}
    markers = ov.single.get_markers(adata, n_genes=n_genes)
    adata.file.close()
    result = {'method': method, 'groupby': groupby, 'markers': {}}
    if hasattr(markers, 'to_dict'):
        markers_dict = markers.to_dict()
        for key, val in markers_dict.items():
            if isinstance(val, dict):
                result['markers'][key] = {
                    str(k): float(v) if isinstance(v, (np.floating,))
                    else int(v) if isinstance(v, (np.integer,))
                    else v
                    for k, v in val.items()
                }
            else:
                result['markers'][key] = val
    return result


# ── Skill 5: differential_expression ─────────────────────────────
@register_skill(
    name='differential_expression',
    description='Perform differential expression analysis between two groups (e.g. Disease vs Control) using Wilcoxon or t-test.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='condition', type='string', description='Column in obs that defines the condition (e.g. Group)'),
        ParamDef(name='ctrl_group', type='string', description='Control group name'),
        ParamDef(name='test_group', type='string', description='Test group name'),
        ParamDef(name='method', type='string', description='Statistical method', enum=['wilcoxon', 't-test'], required=False),
        ParamDef(name='celltype', type='string', description='Optional: restrict to a specific cell type', required=False),
    ],
)
def differential_expression(real_path: str, condition: str, ctrl_group: str, test_group: str, method: str = 'wilcoxon', celltype: str | None = None) -> dict:
    import omicverse as ov
    adata = _read_adata(real_path)
    if condition not in adata.obs.columns:
        adata.file.close()
        return {'error': f'Condition column "{condition}" not found'}
    if ctrl_group not in adata.obs[condition].unique():
        adata.file.close()
        return {'error': f'Control group "{ctrl_group}" not found in {condition}'}
    if test_group not in adata.obs[condition].unique():
        adata.file.close()
        return {'error': f'Test group "{test_group}" not found in {condition}'}

    _ensure_log1p(adata)
    deg = ov.single.DEG(adata, condition=condition, ctrl_group=ctrl_group, test_group=test_group, method=method)

    if celltype and 'CellType' in adata.obs.columns:
        deg.run(celltype_key='CellType', celltype_group=[celltype])
    else:
        deg.run(celltype_key='CellType' if 'CellType' in adata.obs.columns else None, celltype_group=None)

    result = {
        'condition': condition,
        'ctrl_group': ctrl_group,
        'test_group': test_group,
        'method': method,
        'celltype': celltype if celltype and 'CellType' in adata.obs.columns else 'all',
        'degs': [],
    }
    if hasattr(deg, 'result') and deg.result is not None:
        df = deg.result
        if hasattr(df, 'to_dict'):
            records = df.head(50).to_dict('records') if hasattr(df, 'head') else []
            for r in records:
                result['degs'].append({
                    'gene': str(r.get('gene', r.get('index', ''))),
                    'log2fc': float(r.get('log2fc', r.get('log2FoldChange', 0))),
                    'pvalue': float(r.get('pvalue', r.get('pval', 1))),
                    'padj': float(r.get('padj', r.get('qvalue', r.get('padj', 1)))),
                })
    adata.file.close()
    return result


# ── Skill 6: find_related_genes ──────────────────────────────────
@register_skill(
    name='find_related_genes',
    description='Find genes that are co-expressed with a query gene based on expression correlation (Pearson or Spearman).',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name to find related genes for'),
        ParamDef(name='n_genes', type='integer', description='Number of top related genes to return', required=False),
        ParamDef(name='method', type='string', description='Correlation method', enum=['pearson', 'spearman'], required=False),
    ],
)
def find_related_genes(real_path: str, gene: str, n_genes: int = 20, method: str = 'pearson') -> dict:
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close()
        return {'error': f'Gene "{gene}" not found in dataset'}

    from scipy.stats import pearsonr, spearmanr
    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    gene_expr = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()

    corr_func = pearsonr if method == 'pearson' else spearmanr
    results = []
    for i in range(adata.n_vars):
        if i == gene_idx:
            continue
        other_expr = X[:, i].toarray().flatten() if hasattr(X, 'toarray') else X[:, i].flatten()
        corr, pval = corr_func(gene_expr, other_expr)
        results.append({
            'gene': str(adata.var_names[i]),
            'correlation': float(corr),
            'pvalue': float(pval),
        })

    results.sort(key=lambda x: -abs(x['correlation']))
    adata.file.close()
    return {
        'query_gene': gene,
        'method': method,
        'n_genes_analyzed': adata.n_vars - 1,
        'related_genes': results[:n_genes],
    }


# ═══════════════════════════════════════════════════════════════
# New skills adapted from OmicOS/OmicClaw agents
# ═══════════════════════════════════════════════════════════════


# ── Skill 7: aucell_pathway_scoring ───────────────────────────


# ── Skill: expression_plot ──────────────────────────────────
@register_skill(
    name='expression_plot',
    description='Generate Per-Sample BoxPlot or Aggregate BarPlot (same as website tabs 2 & 3). Shows gene expression across cell types, grouped by condition. Use plot_type="boxplot" for per-sample boxplot+strip, "barplot" for aggregate bar chart. Supports expression_pct or mean_expression metric.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name (e.g. ACE2, VWF)'),
        ParamDef(name='plot_type', type='string', description='boxplot (per-sample, default) or barplot (aggregate)', enum=['boxplot', 'barplot'], required=False),
        ParamDef(name='condition_col', type='string', description='Column for condition/group (default: Group)', required=False),
        ParamDef(name='metric', type='string', description='expression_pct (default) or mean_expression', enum=['expression_pct', 'mean_expression'], required=False),
        ParamDef(name='min_cells', type='integer', description='Minimum cells per sample×celltype (default: 10)', required=False),
    ],
)
def expression_plot(real_path: str, gene: str, plot_type: str = 'boxplot',
                    condition_col: str = 'Group', metric: str = 'expression_pct',
                    min_cells: int = 10) -> dict:
    """Direct wrapper around the existing _generate_plot — same as website tabs 2 & 3."""
    import sys, os
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
    from analysis.plots import _generate_plot
    return _generate_plot(real_path, gene, condition_col, metric, plot_type, min_cells, palette_name='default')
