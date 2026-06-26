"""Skill: expression_plot"""
from __future__ import annotations
import os, sys
import numpy as np
from .. import register_skill, ParamDef


@register_skill(
    name='expression_plot',
    description='Per-sample boxplot or aggregate barplot of gene expression by cell type, colored by condition. BEST for "per sample per cell type grouped by Group": use plot_type="boxplot", metric="expression_pct", condition_col="Group" → each dot=one sample, x=CellType, hue=Group. Use plot_type="barplot" for aggregate bars (no per-sample dots). Boxplot shows individual sample distribution + scatter; barplot shows aggregated mean across all cells.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name'),
        ParamDef(name='plot_type', type='string', description='boxplot (per-sample boxplot+stripplot, each dot=one sample) or barplot (aggregate bar, all cells combined)', enum=['boxplot', 'barplot'], required=False),
        ParamDef(name='condition_col', type='string', description='Condition/group column for hue coloring (default: Group)', required=False),
        ParamDef(name='metric', type='string', description='expression_pct (expression percentage, default) or mean_expression', enum=['expression_pct', 'mean_expression'], required=False),
        ParamDef(name='min_cells', type='integer', description='Min cells per (sample, cell_type) combine (default: 10)', required=False),
    ],
)
def expression_plot(real_path: str, gene: str, plot_type: str = 'boxplot',
                    condition_col: str = 'Group', metric: str = 'expression_pct',
                    min_cells: int = 10) -> dict:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    from analysis.plots import _generate_plot
    return _generate_plot(real_path, gene, condition_col, metric, plot_type, min_cells, palette_name='default')
