"""Skill: get_gene_expression"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='get_gene_expression',
    description='Get expression stats + bar chart for one gene. group_by options: CellType (default), Group, Sample, "both" (CellType x-axis + Group hue aggregated bar), "sample_celltype" (per-sample boxplot: x=CellType, y=expression_pct, hue=Group, each dot=one sample). For per-sample boxplot with condition coloring, use group_by="sample_celltype". For aggregate grouped bar, use group_by="both".',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name'),
        ParamDef(name='group_by', type='string', description='Grouping: CellType (default), Group, Sample, both (CellType+Group bar), sample_celltype (per-sample per-cell-type boxplot+stripplot with Group hue), or any obs column name', required=False),
        ParamDef(name='min_cells', type='integer', description='Minimum cells per group to include (default: 0, use 10 for cleaner data)', required=False),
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

    # Case 2: per-sample boxplot (like Per-Sample BoxPlot)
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

    # Case 3: per-sample per cell type → boxplot + stripplot (reuses analysis/plots.py)
    if group_by == 'sample_celltype':
        import sys as _sys, os as _os
        _sys.path.insert(0, _os.path.join(_os.path.dirname(__file__), '..', '..'))
        from analysis.plots import _generate_plot as _gp
        adata.file.close()
        return _gp(real_path, gene, condition_col='Group', metric='expression_pct',
                   plot_type='boxplot', min_cells=min_cells)

    # Case 4: single grouping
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
