---
name: perturbation_analysis
description: "In-silico perturbation — compare cells with high vs low expression of a target gene to predict knockout/overexpression effects on cell state."
title: "Perturbation Analysis"
---

# Perturbation Analysis

## Overview

Simulates gene perturbation by splitting cells into high-expression and low-expression groups for a target gene, then compares their transcriptomic profiles.

## Parameters

| Parameter | Required | Values | Description |
|-----------|----------|--------|-------------|
| `target_gene` | Yes | string | Gene to perturb |
| `perturbation_type` | No | `ko` / `oe` | `ko` = knockout, `oe` = overexpression (default: `ko`) |

## Common Query → Parameter Mapping

| User says | Parameters |
|-----------|-----------|
| "Simulate ACE2 knockout" | `target_gene=ACE2, perturbation_type=ko` |
| "TP53 overexpression effects" | `target_gene=TP53, perturbation_type=oe` |
| "What happens if MYC is knocked out?" | `target_gene=MYC, perturbation_type=ko` |

## Output

Returns: `{target_gene, perturbation_type, affected_genes[{gene, log2fc, pvalue}], n_up, n_down}`
