#!/usr/bin/env python3
"""UMAP data extraction from .h5ad files."""

import sys
from pathlib import Path

import numpy as np
import anndata

def _get_umap_data(real_path: Path, color_by: str = 'CellType',
                   max_points: int = 50000, gene: str = '',
                   palette_name: str = 'default',
                   gene2: str = '') -> dict:
    """Read UMAP coordinates + obs annotations for scatter plot coloring.

    Supports categorical coloring (by obs column) or continuous (by gene expression),
    as well as dual-gene RGB overlay when both gene and gene2 are provided.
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
            var_names = adata.var_names

            def _resolve_gene(query: str) -> tuple[int, str]:
                idx = -1
                name = query
                for i, n in enumerate(var_names):
                    if n.lower() == query.lower():
                        idx = i; name = str(n); break
                if idx < 0:
                    for i, n in enumerate(var_names):
                        if query.lower() in n.lower():
                            idx = i; name = str(n); break
                return idx, name

            gene1_idx, gene1_name = _resolve_gene(gene)

            # ─── Single gene mode ───────────────────────────────
            if gene1_idx >= 0 and not gene2:
                color_type = 'continuous'
                X = adata.X
                col = X[:, gene1_idx]
                gene_expr = col.toarray().flatten() if hasattr(col, 'toarray') else np.array(col).flatten()
                points = []
                sampled_expr_vals = []
                for i in indices:
                    v = float(gene_expr[i])
                    points.append([float(umap[i, 0]), float(umap[i, 1]), v])
                    sampled_expr_vals.append(v)
                min_val = min(sampled_expr_vals) if sampled_expr_vals else 0
                max_val = max(sampled_expr_vals) if sampled_expr_vals else 1
                legend = [{"name": gene1_name, "min": round(min_val, 4), "max": round(max_val, 4)}]

            # ─── Dual-gene RGB overlay mode ─────────────────────
            elif gene1_idx >= 0 and gene2:
                gene2_idx, gene2_name = _resolve_gene(gene2)
                if gene2_idx >= 0:
                    color_type = 'dual_gene'
                    X = adata.X
                    col1 = X[:, gene1_idx]
                    col2 = X[:, gene2_idx]
                    expr1 = col1.toarray().flatten() if hasattr(col1, 'toarray') else np.array(col1).flatten()
                    expr2 = col2.toarray().flatten() if hasattr(col2, 'toarray') else np.array(col2).flatten()

                    # Compute per-gene max for normalization
                    sampled1 = [float(expr1[i]) for i in indices]
                    sampled2 = [float(expr2[i]) for i in indices]
                    max_g1 = max(sampled1) if sampled1 else 1
                    max_g2 = max(sampled2) if sampled2 else 1

                    # Helper: interpolate between low and high RGB along a gradient
                    def _gradient_at(norm_val: float,
                                     low_rgb: tuple[int, int, int],
                                     high_rgb: tuple[int, int, int]) -> tuple[int, int, int]:
                        n = max(0.0, min(1.0, norm_val))
                        return (
                            int(low_rgb[0] + n * (high_rgb[0] - low_rgb[0])),
                            int(low_rgb[1] + n * (high_rgb[1] - low_rgb[1])),
                            int(low_rgb[2] + n * (high_rgb[2] - low_rgb[2])),
                        )

                    points = []
                    colors_hex = []
                    for i in indices:
                        v1 = float(expr1[i])
                        v2 = float(expr2[i])
                        points.append([float(umap[i, 0]), float(umap[i, 1]), v1, v2])
                        # Each gene: low=light (near white), high=fully saturated
                        # Gene1 gradient: light pink → dark red (mirrors single-gene visualMap)
                        c1 = _gradient_at(v1 / max_g1, (255, 245, 240), (165, 15, 21))
                        # Gene2 gradient: light green → dark green
                        c2 = _gradient_at(v2 / max_g2, (240, 255, 245), (21, 165, 15))
                        # Average blend — both genes contribute naturally to the final color
                        r = (c1[0] + c2[0]) // 2
                        g = (c1[1] + c2[1]) // 2
                        b = (c1[2] + c2[2]) // 2
                        colors_hex.append(f'#{r:02x}{g:02x}{b:02x}')

                    legend = [
                        {"name": f"Gene1: {gene1_name}", "color": "#e74c3c",
                         "min": round(min(sampled1), 4), "max": round(max(sampled1), 4)},
                        {"name": f"Gene2: {gene2_name}", "color": "#27ae60",
                         "min": round(min(sampled2), 4), "max": round(max(sampled2), 4)},
                    ]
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
