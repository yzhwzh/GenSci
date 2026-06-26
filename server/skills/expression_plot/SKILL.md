---
name: expression_plot
description: "Publication-quality per-sample boxplot or aggregate barplot of gene expression by cell type, grouped by condition."
title: "Expression Plot"
---

# Expression Plot

## Overview

Generates the same plots as the website's BoxPlot (Tab 2) and AggregateBarPlot (Tab 3). For a single gene, plots expression % or mean expression across cell types, with samples grouped by a condition column (typically Group).

**Key difference from `get_gene_expression`**: This skill shows **per-sample scatter points** (each dot = one sample's value in that cell type), plus boxplot overlay. `get_gene_expression` with `group_by='both'` shows a grouped bar chart (aggregated mean, no per-sample dots).

## Parameters

| Parameter | Required | Values | Description |
|-----------|----------|--------|-------------|
| `gene` | Yes | string | Gene name (case-insensitive) |
| `plot_type` | No | `boxplot` / `barplot` | `boxplot` = per-sample+boxplot, `barplot` = aggregate bar (default: `boxplot`) |
| `condition_col` | No | string | Column name for condition/group (default: `Group`) |
| `metric` | No | `expression_pct` / `mean_expression` | What to plot on y-axis (default: `expression_pct`) |
| `min_cells` | No | integer | Minimum cells per group (default: 10). Set to 0 to include ALL cells with no filter. Default 10 excludes groups too small for reliable ratios. |

## plot_type modes

### `plot_type='boxplot'` (default)
**Per-sample boxplot + scatter stripplot.**
- x-axis: CellType
- Each dot = one sample's expression in that cell type
- Hue/color = condition (Group: Disease vs Control)
- Shows distribution and individual sample values
- **This is the chart to use for "per sample per cell type grouped by Group"**

### `plot_type='barplot'`
**Aggregate bar chart.**
- x-axis: CellType
- Bar height = aggregate expression across ALL cells in that cell type
- Hue = condition (Group)
- No per-sample dots; shows overall expression per group

## Common Query → Parameter Mapping

| User says | Parameters |
|-----------|-----------|
| "Per-sample boxplot of ACE2 by cell type" | `gene=ACE2, plot_type=boxplot` |
| "ACE2 expression percentage/ratio per sample per cell type grouped by Group" | `gene=ACE2, plot_type=boxplot, metric=expression_pct, condition_col=Group` |
| "Expression ratio by CellType and Group" | `gene=ACE2, plot_type=boxplot, metric=expression_pct` |
| "Barplot of VWF by Group" | `gene=VWF, plot_type=barplot, condition_col=Group` |
| "Boxplot of FAP expression_pct min_cells=10" | `gene=FAP, plot_type=boxplot, metric=expression_pct, min_cells=10` |
| "Show ACE2 per sample per cell type" | `gene=ACE2, plot_type=boxplot` |

## Output

Returns `{'image': base64_png, 'width': w, 'height': h}` or `{'error': 'message'}`.
