---
name: get_data_summary
description: "Return a JSON summary of the dataset: cell counts, gene counts, cell types, samples, groups."
title: "Get Data Summary"
---

# Get Data Summary

## Overview

Reads the .h5ad file and returns basic statistics about the dataset. Does not require any gene name. Quick overview of dataset size, composition, and available metadata columns.

## Parameters

| Parameter | Required | Values | Description |
|-----------|----------|--------|-------------|
| `real_path` | Yes | string | Path to the .h5ad file (auto-injected) |

## Output

Returns a JSON dict with:
- `n_cells`: total number of cells
- `n_genes`: total number of genes
- `cell_types[]`: array of {name, count} for each cell type
- `groups[]`: array of {name, count} for each group (if Group column exists)
- `samples[]`: array of sample names (if Sample column exists)
- `n_patients`: patient count (if Patient column exists)
- `n_samples`: sample count
- `obs_columns[]`: all available metadata columns in adata.obs

## Common Query → Parameter Mapping

| User says | Parameters |
|-----------|-----------|
| "Summarize this dataset" | `get_data_summary()` |
| "How many cells and genes?" | `get_data_summary()` |
| "What cell types are present?" | `get_data_summary()` |
| "Dataset overview" | `get_data_summary()` |
