#!/usr/bin/env python3
"""Shared utility functions for analysis modules."""

import numpy as np


# Maximally-distinguishable categorical palette (glasbey-like)
CATEGORICAL_PALETTE = [
    '#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd',
    '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf',
    '#f58231', '#911eb4', '#42d4f5', '#f032e6', '#bfef45',
    '#fabed4', '#469990', '#dcbeff', '#9A6324', '#fffac8',
    '#800000', '#aaffc3', '#808000', '#ffd8b1', '#000075',
    '#a9a9a9', '#ff6f61', '#6b5b95', '#88b04b', '#f7cac9',
    '#92a8d1', '#f4a460', '#b565a7', '#b0c4de', '#3cb371',
    '#fa8072', '#20b2aa', '#778899', '#b0e0e6', '#c71585',
]

# Condition color palette: control -> blue, disease -> bright colors
COND_COLORS = {
    'control': '#3b82f6', 'normal': '#3b82f6', 'healthy': '#3b82f6',
}
COND_PALETTE = [
    '#e41a1c',  # red
    '#377eb8',  # blue
    '#4daf4a',  # green
    '#984ea3',  # purple
    '#ff7f00',  # orange
    '#a65628',  # brown
    '#f781bf',  # pink
    '#999999',  # grey
]


def resolve_gene_indices(var_names, genes: list[str]) -> list[tuple[int, str]]:
    """Unified gene name resolution: exact match first, then partial.

    Returns list of (index, actual_name) tuples. Invalid genes get index -1.
    """
    results = []
    for g in genes:
        idx = -1
        actual = g
        # Exact match first
        for i, n in enumerate(var_names):
            if n.lower() == g.lower():
                idx = i
                actual = str(n)
                break
        if idx < 0:
            # Partial match fallback
            partial = [n for n in var_names if g.lower() in n.lower()]
            if partial:
                idx = list(var_names).index(partial[0])
                actual = str(var_names[idx])
        results.append((idx, actual))
    return results


def resolve_group_column(adata, group_col: str = 'Group') -> str:
    """Fallback chain: Group -> Disease -> Condition -> Diagnosis."""
    if group_col and group_col in adata.obs.columns:
        return group_col
    for c in ('Group', 'Disease', 'Condition', 'Diagnosis'):
        if c in adata.obs.columns:
            return c
    return ''


def cond_sort_key(name: str) -> tuple:
    """Sort: non-control first, control last. Secondary: alphabetically."""
    ln = name.lower()
    is_ctrl = any(k in ln for k in ('control', 'normal', 'healthy'))
    return (1 if is_ctrl else 0, name)


def build_cond_palette(conditions: list[str]) -> dict[str, str]:
    """Assign distinct colors to conditions sequentially (not by hash)."""
    palette = {}
    idx = 0
    for c in conditions:
        if any(k in c.lower() for k in ('control', 'normal', 'healthy')):
            palette[c] = COND_COLORS['control']
        else:
            palette[c] = COND_PALETTE[idx % len(COND_PALETTE)]
            idx += 1
    return palette
