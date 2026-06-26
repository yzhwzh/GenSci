---
name: find_related_genes
description: "Find genes co-expressed with a query gene based on expression correlation (Pearson or Spearman)."
title: "Find Related Genes"
---

# Find Related Genes

## Overview

Finds genes whose expression is correlated with a query gene across all cells. Returns a ranked list of co-expressed genes with correlation scores and p-values.

## Parameters

| Parameter | Required | Values | Description |
|-----------|----------|--------|-------------|
| `gene` | Yes | string | Gene name to find related genes for |
| `n_genes` | No | integer | Number of top related genes (default: 20) |
| `method` | No | `pearson` / `spearman` | Correlation method (default: pearson) |

## Common Query → Parameter Mapping

| User says | Parameters |
|-----------|-----------|
| "Find genes co-expressed with ACE2" | `gene=ACE2` |
| "Genes correlated with VWF" | `gene=VWF, method=pearson` |
| "Top 10 related genes for CD79A" | `gene=CD79A, n_genes=10` |
| "What genes are similar to TP53?" | `gene=TP53` |

## Output

Returns: `{gene, related_genes[{gene, correlation, pvalue}], method, n_found}`
