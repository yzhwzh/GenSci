"""Skill: expression_plot"""
from __future__ import annotations
import os, sys
import numpy as np
from .. import register_skill, ParamDef


@register_skill(
    name='expression_plot',
    description='Generate Per-Sample BoxPlot or Aggregate BarPlot (same as website tabs 2 & 3). Shows gene expression across cell types, grouped by condition. Use plot_type="boxplot" for per-sample boxplot+strip, "barplot" for aggregate bar chart.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='gene', type='string', description='Gene name'),
        ParamDef(name='plot_type', type='string', description='boxplot or barplot', enum=['boxplot', 'barplot'], required=False),
        ParamDef(name='condition_col', type='string', description='Condition column (default: Group)', required=False),
        ParamDef(name='metric', type='string', description='expression_pct or mean_expression', enum=['expression_pct', 'mean_expression'], required=False),
        ParamDef(name='min_cells', type='integer', description='Min cells per combo (default: 10)', required=False),
    ],
)
def expression_plot(real_path: str, gene: str, plot_type: str = 'boxplot',
                    condition_col: str = 'Group', metric: str = 'expression_pct',
                    min_cells: int = 10) -> dict:
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))
    from analysis.plots import _generate_plot
    return _generate_plot(real_path, gene, condition_col, metric, plot_type, min_cells, palette_name='default')
