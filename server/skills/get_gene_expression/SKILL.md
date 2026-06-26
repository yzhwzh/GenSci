---
name: get_gene_expression
description: "Return expression stats + plot for a gene, grouped by CellType, Sample, Group, or combinations."
title: "Get Gene Expression"
---

# Get Gene Expression

## Overview

Computes expression statistics and optionally renders a publication-quality plot for a single gene. Can group by CellType, Sample, Group, or multi-level combinations.

## Parameters

| Parameter | Required | Values | Description |
|-----------|----------|--------|-------------|
| `gene` | Yes | string | Gene name (case-insensitive) |
| `group_by` | No | `CellType` / `Sample` / `Group` / `both` / `sample_celltype` / any obs column | How to group cells. Default: `CellType` |
| `min_cells` | No | integer (0+) | Minimum cells per group to include (default: 0) |

## group_by modes and what they produce

### `group_by='CellType'` (default)
Group by cell type only. Returns a bar chart with mean expression per cell type.

### `group_by='Sample'`
Group by Sample. Returns a bar chart with mean expression per sample.

### `group_by='Group'`
Group by Group (disease/control). Returns a bar chart with mean expression per group.

### `group_by='both'`
**Two-level grouping**: CellType on x-axis, Group as hue. Returns a grouped bar chart showing mean expression for each (CellType, Group) combination. All samples are aggregated.

### `group_by='sample_celltype'`
**Per-sample + per-cell-type + Group hue.** Each dot = one sample's expression in one cell type. Returns a boxplot: CellType on x-axis, expression value on y-axis, Group as hue color. This is the mode for queries like "per sample per cell type grouped by Group".

### `group_by=<any obs column>`
Group by any column in adata.obs (e.g. `Patient`, `Stage`, `Region`).

## Common Query → Parameter Mapping

| User says | Parameters |
|-----------|-----------|
| "Show ACE2 expression by cell type" | `gene=ACE2, group_by=CellType` |
| "ACE2 expression per sample" | `gene=ACE2, group_by=Sample` |
| "ACE2 expression ratio per sample per cell type grouped by Group" | `gene=ACE2, group_by=sample_celltype` |
| "ACE2 expression by CellType and Group" | `gene=ACE2, group_by=both` |
| "ACE2 in Disease vs Control" | `gene=ACE2, group_by=Group` |
| "Expression of VWF per sample" | `gene=VWF, group_by=Sample` |
| "ACE2 per sample per cell type" | `gene=ACE2, group_by=sample_celltype` |

## Output

Returns a JSON dict with:
- `gene`: gene name
- `groups[]`: array of group entries with `group`, `n_cells`, `mean_expression`, `expression_pct`
- `plot`: (optional) base64-encoded PNG image
- `group_by`: the grouping mode used

For `group_by='sample_celltype'` mode, additionally returns:
- `data[]`: per-sample-per-celltype rows with `CellType`, `Sample`, `Group`, `value`
- `n_samples`: number of samples
- `metric`: the metric used
