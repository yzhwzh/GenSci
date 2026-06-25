# GSEA / enrichment quick commands

Signatures verified against the OmicVerse source (`ov.bulk._Enrichment`,
`ov.utils._data`, `ov.bulk._Deseq2`). APIs change between releases —
confirm with `registry_lookup` before use.

## Gene-set collections — pass a name, not a pre-built dict

`pyGSEA` and `geneset_enrichment` take the collection directly as the
`pathways_dict` argument — an Enrichr library name, a local
`.gmt`/`.txt` path, or a prepared dict. A name/path is resolved
internally (auto-downloaded from Enrichr, cached under `./genesets/`).

```python
import omicverse as ov
# all three forms are valid for `pathways_dict`:
#   'MSigDB_Hallmark_2020'        - Enrichr library name (auto-downloaded)
#   'genesets/h.all.symbols.gmt'  - a local .gmt / .txt path
#   {pathway: [genes], ...}       - a prepared dict
```

`ov.utils.geneset_prepare('<name-or-path>', organism='Human')` returns
the `dict {pathway_name: [gene_symbols]}` explicitly — use it when you
want the dict itself (to inspect, filter, or combine collections).

## Pre-ranked GSEA — `ov.bulk.pyGSEA`

```python
import pandas as pd

# rnk: a 2-column DataFrame [gene_name, rnk], sorted by rnk descending.
# `de` is a DE results table; adapt the column names.
rnk = (pd.DataFrame({'gene_name': de['gene_symbol'].values,
                     'rnk':       de['log2FoldChange'].values})
         .dropna()
         .sort_values('rnk', ascending=False)
         .reset_index(drop=True))

gsea = ov.bulk.pyGSEA(rnk, 'MSigDB_Hallmark_2020', permutation_num=1000)
enr  = gsea.enrichment(pval=0.05)        # filtered to fdr < pval
# enr columns: Term, es, nes, fdr (also copied to P-value), matched_size,
#              geneset_size, logp, logc (== nes), num, fraction
# query a specific pathway by a name keyword:
enr.loc[enr['Term'].str.contains('<keyword>', case=False)][['Term', 'nes', 'fdr']]

fig = gsea.plot_gsea(term_num=0)         # running-enrichment curve for one term
```

`pyGSEA(gene_rnk, pathways_dict, processes=8, permutation_num=100,
outdir='./enrichr_gsea', cutoff=0.5, organism='Human')` — `pathways_dict`
is a name, a path, or a dict;
`.enrichment(format='png', pval=0.05, seed=112)`;
`.plot_gsea(term_num=0, gene_set_title='', figsize=(3, 4), cmap='RdBu_r')`.

A `pyDEG` object can build `rnk` directly with
`dds.ranking2gsea(rank_max=200, rank_min=274)` — but its metric is
signed `-log10(p)`, not plain log2FC, and `rank_max`/`rank_min` clamp
±inf and must bracket the real data range. Build `rnk` by hand (as
above) when the task asks for log2FC ranking.

The functional form (no class) is
`ov.bulk.geneset_enrichment_GSEA(gene_rnk, pathways_dict, processes=8,
permutation_num=100, outdir='./enrichr_gsea', format='png', seed=112,
organism='Human')`.

## Over-representation (ORA) — `ov.bulk.geneset_enrichment`

```python
# background: the expressed / tested gene universe — pass it explicitly.
background = de.dropna(subset=['log2FoldChange']).index.tolist()

enr = ov.bulk.geneset_enrichment(
    gene_list=deg_genes,                  # a discrete DEG / marker list
    pathways_dict='MSigDB_Hallmark_2020', # a name, a .gmt/.txt path, or a dict
    pvalue_type='auto',                   # 'auto' / 'adjust' / raw
    organism='Human',
    background=background,
)
# enr columns: Term, Overlap, P-value, Adjusted P-value, Odds Ratio,
#              Genes, logp, logc, num, fraction
```

`geneset_enrichment(gene_list, pathways_dict, pvalue_threshold=0.05,
pvalue_type='auto', organism='Human', description='None',
background=None, outdir='./enrichr', cutoff=0.5)`. When `background`
is `None` it falls back to the union of genes in `pathways_dict`;
pass the experiment's expressed-gene universe instead. Judge
significance on `Adjusted P-value` (BH-FDR), not the raw `P-value`.

## Plot enrichment results

```python
# single result table — bubble plot
ov.bulk.geneset_plot(enr, num=10, figsize=(2, 4), cmap='YlGnBu')

# several result tables side by side
enr_dict    = {'up': enr_up, 'down': enr_down}
colors_dict = {'up': '#c0392b', 'down': '#2c70b8'}
ov.bulk.geneset_plot_multi(enr_dict, colors_dict, num=5)
```

`geneset_plot(enrich_res, num=10, figsize=(2, 4), cmap='YlGnBu',
ax=None)`; `geneset_plot_multi(enr_dict, colors_dict, num=5,
fontsize=10, figsize=(2, 4), cmap='YlGnBu', ax=None)`.
