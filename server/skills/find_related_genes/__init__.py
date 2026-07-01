"""Skill: find_related_genes — correlation + co-expression Venn/UpSet."""
from __future__ import annotations
import json, urllib.request, io, base64
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
import anndata
from .. import register_skill, ParamDef
from .._base import _read_adata


@register_skill(
    name='find_related_genes',
    description='GENE CORRELATION (mode=find): give ONE gene, find its top correlated genes. '
                'CO-EXPRESSION (mode=coexpress): give 2+ genes (comma-separated), draw Venn/UpSet of how many cells express each combination. '
                'CRITICAL: If user names multiple genes (e.g. "EGFR, PD1, PSMA"), use mode="coexpress". '
                'If user names only ONE gene (e.g. "ACE2"), use mode="find".',
    params=[
        ParamDef(name='real_path', type='string', description='Path to .h5ad file'),
        ParamDef(name='gene', type='string', description='Query gene (for mode=find). Single gene name.', required=False),
        ParamDef(name='genes', type='string', description='Comma-separated genes (for mode=coexpress, e.g. EGFR,PD1,PSMA)', required=False),
        ParamDef(name='mode', type='string', description='find (single gene correlation) or coexpress (multiple genes Venn/UpSet)',
                 enum=['find', 'coexpress'], required=False),
        ParamDef(name='celltype', type='string', description='Optional: filter to a cell type (e.g. T Cell)', required=False),
        ParamDef(name='n_genes', type='integer', description='Top genes to return (for mode=find, default: 20)', required=False),
        ParamDef(name='method', type='string', description='pearson or spearman (for mode=find)', enum=['pearson', 'spearman'], required=False),
    ],
)
def find_related_genes(real_path: str, gene: str = '', genes: str = '', mode: str = '',
                       celltype: str = '', n_genes: int = 20, method: str = 'pearson') -> dict:
    # Auto-detect mode: multiple comma-separated genes → coexpress
    if not mode and genes and ',' in genes:
        mode = 'coexpress'
    if mode == 'coexpress' or (not mode and ',' in (genes or '')):
        return _coexpress(real_path, genes or gene, celltype)
    return _find(real_path, gene or (genes.split(',')[0] if genes else ''), celltype, n_genes, method)


# ── Mode: find (single gene correlation) ─────────────────────────

def _find(real_path, gene, celltype, n_genes, method):
    adata = _read_adata(real_path)
    if gene not in adata.var_names:
        adata.file.close(); return {'error': f'Gene "{gene}" not found'}
    # Subset cell type
    if celltype and 'CellType' in adata.obs.columns:
        m = adata.obs['CellType'].astype(str).str.contains(celltype, case=False, na=False)
        if m.any(): adata = adata[m].copy()
    gene_idx = list(adata.var_names).index(gene)
    X = adata.X
    n_total = adata.n_vars

    import scanpy as sc
    hvg = adata.copy() if adata.isbacked else adata
    sc.pp.highly_variable_genes(hvg, n_top_genes=2000, flavor='seurat', inplace=False)
    hvg_mask = hvg.var['highly_variable'].values
    if hasattr(hvg, 'file') and hvg.isbacked: hvg.file.close()
    hvg_mask[gene_idx] = True
    hvg_indices = np.where(hvg_mask)[0]

    q = X[:, gene_idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, gene_idx].flatten()
    q_z = (q - q.mean()) / (q.std() + 1e-10)

    def _chunk(idxs):
        b = X[:, idxs]; d = b.toarray() if hasattr(b, 'toarray') else b
        m = d.mean(axis=0); s = d.std(axis=0) + 1e-10
        return (q_z @ ((d - m) / s)) / (q_z.shape[0] - 1)

    results = []
    cs = min(500, len(hvg_indices))
    for st in range(0, len(hvg_indices), cs):
        en = min(st + cs, len(hvg_indices))
        for j, idx in enumerate(hvg_indices[st:en]):
            if idx == gene_idx: continue
            cors = _chunk([idx])
            results.append({'gene': str(adata.var_names[idx]), 'correlation': float(cors[0]), 'pvalue': 0.0})

    results.sort(key=lambda x: -abs(x['correlation']))
    adata.file.close()
    return {'query_gene': gene, 'mode': 'find', 'method': method,
            'n_hvgs_used': len(hvg_indices), 'related_genes': results[:n_genes]}


# ── Mode: coexpress (multi-gene Venn/UpSet) ──────────────────────

# Manual alias overrides (MyGene.info sometimes matches wrong gene)
GENE_ALIASES = {'PD1': 'PDCD1', 'PD-1': 'PDCD1', 'CD279': 'PDCD1'}

def _validate(gene_list):
    results = {}
    for g in gene_list:
        ug = g.upper()
        if ug in GENE_ALIASES:
            results[g] = {'input': g, 'symbol': GENE_ALIASES[ug], 'found': True}; continue
        url = f'https://mygene.info/v3/query?q={g}&fields=symbol&species=human'
        try:
            d = json.loads(urllib.request.urlopen(url, timeout=5).read())
            hits = d.get('hits', []); sym = hits[0].get('symbol', g) if hits else g
            results[g] = {'input': g, 'symbol': sym, 'found': bool(hits)}
        except: results[g] = {'input': g, 'symbol': g, 'found': False}
    return results


def _venn(sets, total):
    from matplotlib_venn import venn2, venn3
    fig, ax = plt.subplots(figsize=(6, 5))
    labels = list(sets.keys()); vals = list(sets.values())
    colors = ['skyblue', 'lightgreen', 'salmon']
    if len(vals) == 2:
        venn2([vals[0], vals[1]], set_labels=(labels[0], labels[1]), set_colors=colors[:2], alpha=0.7)
    else:
        venn3([vals[0], vals[1], vals[2]], set_labels=(labels[0], labels[1], labels[2]), set_colors=colors, alpha=0.7)
    ax.set_title(f'Co-expression ({total} cells)', fontsize=12, fontweight='bold')
    plt.tight_layout(); buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig); return buf.getvalue()


def _upset(sets, total):
    from upsetplot import from_contents, plot
    data = from_contents({k: list(v) for k, v in sets.items()})
    fig = plt.figure(figsize=(max(8, len(sets)*1.5), 5))
    plot(data, subset_size='auto', show_counts='%d')
    plt.suptitle(f'Co-expression UpSet ({total} cells)', fontsize=12, fontweight='bold')
    plt.tight_layout(); buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=200, bbox_inches='tight', facecolor='white')
    plt.close(fig); return buf.getvalue()


def _coexpress(real_path, genes, celltype):
    gene_list = [g.strip() for g in genes.split(',') if g.strip()]
    if len(gene_list) < 2: return {'error': 'Need ≥2 genes'}
    v = _validate(gene_list)
    valid = [x['symbol'] for x in v.values() if x['found']]
    errors = [x['input'] for x in v.values() if not x['found']]
    if not valid: return {'error': f'No genes found: {errors}'}

    adata = _read_adata(real_path)
    if celltype and 'CellType' in adata.obs.columns:
        m = adata.obs['CellType'].astype(str).str.contains(celltype, case=False, na=False)
        if m.any(): adata = adata[m].copy()
    X = adata.X; var_names = list(adata.var_names)
    sets = {}
    for g in valid:
        if g not in var_names: continue
        idx = var_names.index(g)
        expr = X[:, idx].toarray().flatten() if hasattr(X, 'toarray') else X[:, idx].flatten()
        sets[g] = set(np.where(expr > 0)[0].tolist())
    adata.file.close()
    if len(sets) < 2: return {'error': 'Too few genes found'}
    # Use UpSet if user requested 4+ genes (even if some missing from data)
    requested_n = len(gene_list)
    img = _upset(sets, adata.n_obs) if requested_n >= 4 else _venn(sets, adata.n_obs)
    result = {'plot': base64.b64encode(img).decode(), 'mode': 'coexpress',
              'plot_type': 'venn' if len(sets) <= 3 else 'upset',
              'n_genes': len(sets), 'n_cells': adata.n_obs}
    if errors: result['validation_errors'] = errors; result['used_symbols'] = valid
    return result
