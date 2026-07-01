"""Skill: co_expression — gene co-expression Venn/UpSet plot."""
from __future__ import annotations
import json, urllib.request, io, base64
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from .. import register_skill, ParamDef
from .._base import _read_adata


def _validate(gene_list: list[str]) -> dict:
    results = {}
    for g in gene_list:
        url = f'https://mygene.info/v3/query?q={g}&fields=symbol&species=human'
        try:
            d = json.loads(urllib.request.urlopen(url, timeout=5).read())
            hits = d.get('hits', [])
            sym = hits[0].get('symbol', g) if hits else g
            results[g] = {'input': g, 'symbol': sym, 'found': bool(hits)}
        except:
            results[g] = {'input': g, 'symbol': g, 'found': False}
    return results


def _venn(sets: dict, total: int) -> bytes:
    from matplotlib_venn import venn2, venn3
    fig, ax = plt.subplots(figsize=(6, 5))
    labels = list(sets.keys()); vals = list(sets.values())
    colors = ['skyblue', 'lightgreen', 'salmon']
    if len(vals) == 2:
        venn2([vals[0], vals[1]], set_labels=(labels[0], labels[1]),
              set_colors=colors[:2], alpha=0.7)
    else:
        venn3([vals[0], vals[1], vals[2]],
              set_labels=(labels[0], labels[1], labels[2]),
              set_colors=colors, alpha=0.7)
    ax.set_title(f'Co-expression ({total} cells)', fontsize=12, fontweight='bold')
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig); return buf.getvalue()


def _upset(sets: dict, total: int) -> bytes:
    from upsetplot import from_contents, plot
    data = from_contents({k: set(v) for k, v in sets.items()})
    fig = plt.figure(figsize=(max(8, len(sets)*1.5), 5))
    plot(data, subset_size='auto', show_counts='%d')
    plt.suptitle(f'Co-expression UpSet ({total} cells)', fontsize=12, fontweight='bold')
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig); return buf.getvalue()


@register_skill(
    name='co_expression',
    description='Analyze co-expression of 2+ genes. Returns Venn (2-3 genes) or UpSet (4+) plot.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to .h5ad file'),
        ParamDef(name='genes', type='string', description='Comma-separated genes (e.g. EGFR,PD1,PSMA)'),
        ParamDef(name='celltype', type='string', description='Cell type to subset (e.g. T Cell). Leave empty for all cells.', required=False),
    ],
)
def co_expression(real_path: str, genes: str, celltype: str = '') -> dict:
    gene_list = [g.strip() for g in genes.split(',') if g.strip()]
    if len(gene_list) < 2: return {'error': 'Need ≥2 genes'}

    v = _validate(gene_list)
    valid = [x['symbol'] for x in v.values() if x['found']]
    errors = [x['input'] for x in v.values() if not x['found']]
    if not valid: return {'error': f'No genes found: {errors}'}

    adata = _read_adata(real_path)
    # Filter by cell type if specified
    if celltype and 'CellType' in adata.obs.columns:
        mask = adata.obs['CellType'].astype(str).str.contains(celltype, case=False, na=False)
        if mask.any():
            adata = adata[mask].copy()
    X = adata.X if hasattr(adata, 'X') else adata.X
    var_names = list(adata.var_names)
    sets = {}
    for g in valid:
        if g not in var_names: continue
        idx = var_names.index(g)
        expr = X[:, idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, idx].flatten()
        sets[g] = set(np.where(expr > 0)[0].tolist())
    adata.file.close()

    if len(sets) < 2: return {'error': 'Too few genes found in data'}

    img = _venn(sets, adata.n_obs) if len(sets) <= 3 else _upset(sets, adata.n_obs)
    result = {'plot': base64.b64encode(img).decode(), 'plot_type': 'venn' if len(sets) <= 3 else 'upset',
              'n_genes': len(sets), 'n_cells': adata.n_obs}
    if errors: result['validation_errors'] = errors; result['used_symbols'] = valid
    return result
