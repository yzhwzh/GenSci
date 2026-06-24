#!/usr/bin/env python3
"""UMAP data extraction from .h5ad files."""

import sys
from pathlib import Path

import numpy as np
import anndata

def _get_umap_data(real_path: Path, color_by: str = 'CellType',
                   max_points: int = 50000, gene: str = '',
                   palette_name: str = 'default') -> dict:
    """Read UMAP coordinates + obs annotations for scatter plot coloring.

    Supports categorical coloring (by obs column) or continuous (by gene expression).
    """
    try:
        adata = anndata.read_h5ad(str(real_path), backed='r')
        n_cells = adata.n_obs

        if 'X_umap' not in adata.obsm:
            adata.file.close()
            return {'error': 'No X_umap in obsm'}

        umap = adata.obsm['X_umap']
        step = max(1, n_cells // max_points)
        indices = range(0, n_cells, step)

        # Build points array
        points = [[float(umap[i, 0]), float(umap[i, 1])] for i in indices]

        colors_hex = []
        legend = []
        color_type = 'categorical'

        if color_by == 'Gene' and gene:
            # Gene expression coloring - continuous
            color_type = 'continuous'
            var_names = adata.var_names
            gene_idx = -1
            gene_name = gene
            for i, n in enumerate(var_names):
                if n.lower() == gene.lower():
                    gene_idx = i
                    gene_name = str(n)
                    break
            if gene_idx < 0:
                # Try partial match
                for i, n in enumerate(var_names):
                    if gene.lower() in n.lower():
                        gene_idx = i
                        gene_name = str(n)
                        break

            if gene_idx >= 0:
                X = adata.X
                col = X[:, gene_idx]
                gene_expr = col.toarray().flatten() if hasattr(col, 'toarray') else np.array(col).flatten()
                # Include expression value as 3rd element for ECharts visualMap
                points = []
                sampled_expr_vals = []
                for i in indices:
                    v = float(gene_expr[i])
                    points.append([float(umap[i, 0]), float(umap[i, 1]), v])
                    sampled_expr_vals.append(v)
                # Min/max for visualMap
                min_val = min(sampled_expr_vals) if sampled_expr_vals else 0
                max_val = max(sampled_expr_vals) if sampled_expr_vals else 1
                legend = [{"name": gene_name, "min": round(min_val, 4), "max": round(max_val, 4)}]
        elif color_by in adata.obs.columns:
            # Categorical coloring by obs column
            from collections import Counter
            from analysis.utils import CATEGORICAL_PALETTE_MAP
            vals = adata.obs[color_by].values
            label_counts = Counter(str(v) for v in vals)
            unique_labels = sorted(label_counts.keys())

            palette = CATEGORICAL_PALETTE_MAP.get(palette_name, CATEGORICAL_PALETTE_MAP['default'])
            label_to_color = {}
            for j, lbl in enumerate(unique_labels):
                c = palette[j % len(palette)]
                label_to_color[lbl] = c
                legend.append({'name': lbl, 'color': c, 'count': label_counts[lbl]})

            sampled_vals = [str(vals[i]) for i in indices]
            colors_hex = [label_to_color.get(v, '#999999') for v in sampled_vals]

        adata.file.close()
        return {
            'points': points,
            'colors': colors_hex,
            'legend': legend,
            'color_type': color_type,
            'n_cells': n_cells,
            'sampled': step > 1,
            'sample_step': step,
        }
    except Exception as e:
        print(f'[GenSci] UMAP data error: {e}', file=sys.stderr)
        import traceback
        traceback.print_exc()
        return {'error': str(e)}
