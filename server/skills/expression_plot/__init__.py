"""Skill: expression_plot — unified gene expression visualization.

Merged from legacy get_gene_expression + expression_plot.
Supports: boxplot, barplot, grouped_bar, simple_bar.
"""
from __future__ import annotations
import os, sys, numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _init_publication_style


@register_skill(
    name='expression_plot',
    description='Gene expression visualization: boxplot (per-sample), barplot (aggregate), '
                'grouped_bar (CellType x Group). '
                'CRITICAL: "expression ratio", "expression percentage", "表达比例" → metric="expression_pct" (default). '
                'Filters groups with <10 cells by default (min_cells) to avoid unreliable ratios.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name (case-insensitive)'),
        ParamDef(name='plot_type', type='string',
                 description='boxplot (per-sample+stripplot, default), barplot (aggregate), grouped_bar (CellType×Group), simple_bar',
                 enum=['boxplot', 'barplot', 'grouped_bar', 'simple_bar'], required=False),
        ParamDef(name='condition_col', type='string',
                 description='Column for group hue (default: Group, use "None" for no grouping)', required=False),
        ParamDef(name='metric', type='string',
                 description='expression_pct (expression %, default) or mean_expression',
                 enum=['expression_pct', 'mean_expression'], required=False),
        ParamDef(name='min_cells', type='integer',
                 description='Min cells per group (default: 10). Set to 0 to include ALL cells with NO filtering. Default 10 excludes small groups where ratios are unreliable.', required=False),
        ParamDef(name='group_by', type='string',
                 description='DEPRECATED: use plot_type instead. CellType, Group, Sample, both, sample_celltype',
                 required=False),
    ],
)
def expression_plot(real_path: str, gene: str, plot_type: str = 'boxplot',
                    condition_col: str = 'Group', metric: str = 'expression_pct',
                    min_cells: int = 10, group_by: str = '') -> dict:
    """Unified gene expression plot. Handles group_by backward compat."""
    # ── Backward compat: map old group_by to new plot_type ──
    if group_by and not plot_type:
        mapping = {'CellType': 'simple_bar', 'Group': 'simple_bar',
                   'both': 'grouped_bar', 'sample': 'boxplot',
                   'sample_celltype': 'boxplot'}
        plot_type = mapping.get(group_by, 'boxplot')

    # ── Delegation ──────────────────────────────────────────
    if plot_type in ('boxplot', 'barplot'):
        # Uses _generate_plot from analysis.plots (per-sample boxplot/barplot)
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
        from analysis.plots import _generate_plot
        return _generate_plot(real_path, gene, condition_col, metric, plot_type, min_cells)

    # ── grouped_bar: CellType×Group grouped bar chart ───────
    if plot_type == 'grouped_bar':
        return _grouped_bar_plot(real_path, gene, condition_col, metric, min_cells)

    # ── simple_bar: single grouping bar chart ────────────────
    if plot_type == 'simple_bar':
        return _simple_bar_plot(real_path, gene, condition_col, metric)

    return {'error': f'Unknown plot_type: {plot_type}'}


# ── Grouped bar (CellType × Group) ─────────────────────────────

def _grouped_bar_plot(real_path: str, gene: str, condition_col: str,
                      metric: str, min_cells: int) -> dict:
    """CellType x-axis, Group hue. Aggregates across all cells (not per-sample)."""
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close(); return {'error': f'Gene "{gene}" not found'}

    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    expr = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()

    has_ct = 'CellType' in adata.obs.columns
    has_cond = condition_col and condition_col != 'None' and condition_col in adata.obs.columns

    if not has_ct:
        adata.file.close(); return {'error': 'CellType column not found'}

    ct_cats = adata.obs['CellType'].cat.categories if hasattr(adata.obs['CellType'], 'cat') \
        else sorted(adata.obs['CellType'].unique())
    cond_cats = adata.obs[condition_col].cat.categories if has_cond and hasattr(adata.obs[condition_col], 'cat') \
        else sorted(adata.obs[condition_col].unique()) if has_cond else ['All']

    rows = []
    for ct in ct_cats:
        for cond in cond_cats:
            mask = (adata.obs['CellType'] == ct)
            if has_cond:
                mask = mask & (adata.obs[condition_col] == cond)
            n = mask.sum()
            if n < min_cells: continue
            sub = expr[mask.values]
            val = float(np.mean(sub > 0) * 100) if metric == 'expression_pct' else float(np.mean(sub))
            rows.append({'CellType': str(ct), 'Condition': str(cond), 'Value': val, 'n_cells': int(n)})

    if not rows:
        adata.file.close(); return {'error': 'Insufficient data'}
    df = pd.DataFrame(rows)
    adata.file.close()

    # Plot
    _init_publication_style()
    n_ct = len(ct_cats)
    fig, ax = plt.subplots(figsize=(max(5, n_ct * 0.8), 4.5))
    palette = sns.color_palette('Set2', n_colors=len(cond_cats))
    bar_width = 0.8 / max(len(cond_cats), 1)
    for i, cond in enumerate(cond_cats):
        cd = df[df['Condition'] == cond]
        x_pos = range(len(cd))
        offsets = [p + (i - len(cond_cats)/2 + 0.5) * bar_width for p in x_pos]
        ax.bar(offsets, cd['Value'], width=bar_width * 0.9,
               label=str(cond), color=palette[i], edgecolor='white', linewidth=0.5)
    ax.set_xticks(range(n_ct))
    ax.set_xticklabels([str(c) for c in ct_cats], rotation=35, ha='right', fontsize=9)
    ylabel = '% Expressing' if metric == 'expression_pct' else 'Mean Expression'
    ax.set_ylabel(ylabel, fontsize=11)
    ax.set_title(f'{gene} expression by CellType and {condition_col}', fontsize=12, fontweight='bold')
    ax.legend(fontsize=8, frameon=True, facecolor='white', edgecolor='lightgray')
    sns.despine(top=True, right=True)
    plt.tight_layout()
    img = _img_to_base64(fig)
    plt.close(fig)
    return {'image': img, 'gene': gene, 'plot_type': 'grouped_bar', 'metric': metric}


# ── Simple bar (single grouping) ────────────────────────────────

def _simple_bar_plot(real_path: str, gene: str, group_col: str,
                     metric: str) -> dict:
    """Single grouping bar chart (by CellType, Group, or any obs column)."""
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close(); return {'error': f'Gene "{gene}" not found'}

    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    expr = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()

    # Determine grouping column
    if group_col and group_col != 'None' and group_col in adata.obs.columns:
        col = group_col
    elif 'CellType' in adata.obs.columns:
        col = 'CellType'
    elif 'Group' in adata.obs.columns:
        col = 'Group'
    else:
        col = None

    if not col:
        adata.file.close(); return {'error': 'No valid grouping column found'}

    cats = adata.obs[col].cat.categories if hasattr(adata.obs[col], 'cat') \
        else sorted(adata.obs[col].unique())

    rows = []
    for cat in cats:
        mask = adata.obs[col] == cat
        if mask.sum() == 0: continue
        sub = expr[mask.values]
        val = float(np.mean(sub > 0) * 100) if metric == 'expression_pct' else float(np.mean(sub))
        rows.append({'group': str(cat), 'n_cells': int(mask.sum()), 'value': val})

    adata.file.close()

    _init_publication_style()
    fig, ax = plt.subplots(figsize=(max(4, len(rows) * 0.6), 4))
    labels = [r['group'] for r in rows]
    means = [r['value'] for r in rows]
    palette = sns.color_palette('husl', n_colors=len(labels))
    bars = ax.bar(range(len(labels)), means, color=palette, edgecolor='white', linewidth=0.5, width=0.7)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=35, ha='right', fontsize=9)
    ylabel = '% Expressing' if metric == 'expression_pct' else 'Mean Expression'
    ax.set_ylabel(ylabel, fontsize=11)
    ax.set_title(f'{gene} expression by {col}', fontsize=12, fontweight='bold')
    for bar, v in zip(bars, means):
        if v > 0:
            ax.text(bar.get_x() + bar.get_width()/2, bar.get_height(), f'{v:.1f}',
                    ha='center', va='bottom', fontsize=7, color='dimgray')
    sns.despine(top=True, right=True)
    plt.tight_layout()
    img = _img_to_base64(fig)
    plt.close(fig)
    return {'image': img, 'gene': gene, 'group_by': col, 'metric': metric}
