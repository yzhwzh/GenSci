---
name: pathway_enrichment
description: "GSEA and pathway enrichment analysis using GO/KEGG/Reactome. Use execute_python to run."
title: "Pathway Enrichment"
---

# Pathway Enrichment

## Overview

Run via the `execute_python` tool. See `scripts/example.py` for a working template.

## Tutorial Reference

https://omicverse.readthedocs.io/en/latest/Tutorials-single/t_enrichment.html

## Common Usage

| Parameter | Description |
|-----------|-------------|
| `real_path` | Path to .h5ad file (available as variable) |
| See `scripts/example.py` | Adjust gene/celltype parameters as needed |

## Output

Prints JSON with analysis results.
