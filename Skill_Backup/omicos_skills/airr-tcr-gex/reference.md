# Joint single-cell TCR + GEX (CoNGA-style) — quick commands

## Load a paired scTCR + GEX dataset

```python
import omicverse as ov
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
ov.plot_set()

adata = ov.datasets.airr_tcr_antigen()      # 6,500 cells x ~2,012 genes
# .X log-normalised, .layers['counts'] raw UMIs
# .obsm['X_pca'] / ['X_umap'], .obs['leiden'], ov.airr chain slots in .obs
# dextramer calls: .obs['antigen' / 'antigen_epitope' / 'antigen_species']
assert 'X_pca' in adata.obsm
print(adata.obs['antigen_species'].value_counts())
```

## Clonotypes — single-cell ov.airr steps (see the airr-singlecell skill)

```python
ov.airr.chain_qc(adata)                                            # obs['chain_pairing']
ov.airr.define_clonotypes(adata)                                   # obs['clone_id']  (REQUIRED by conga_score)
ov.airr.define_clonotype_clusters(adata, metric='hamming',
                                  sequence='aa', cutoff=2)         # obs['cc_clone_id']  (TCR axis for conga_clusters)
ov.airr.clonal_expansion(adata)                                    # obs['clonal_expansion']
```

## 1. Graph-vs-graph CoNGA score

```python
ov.airr.conga_score(adata, gex_rep='X_pca', n_neighbors=10, sequence='aa')
# writes obs['conga_pvalue', 'conga_pvalue_adj', 'conga_score', 'conga_overlap']
# uns['conga'] = {gex_rep, n_neighbors, sequence, tcr_backend, n_hits}
print(adata.uns['conga'])

hits = adata.obs['conga_pvalue_adj'] < 0.05
adata.obs['conga_hit'] = pd.Categorical(np.where(hits, 'CoNGA hit', 'not a hit'))
print(f"CoNGA hits (FDR<0.05): {hits.sum()} / {adata.n_obs}")

# CoNGA score on the UMAP
ov.airr.conga_score_plot(adata, basis='X_umap', title='Graph-vs-graph CoNGA score')
plt.show()

# guard check — hits should not be a re-description of clone size
print(pd.crosstab(adata.obs['clonal_expansion'], adata.obs['conga_hit'],
                  normalize='index').round(3))
```

## 2. CoNGA clusters — (GEX-cluster x TCR-cluster) coherent groups

```python
ov.airr.conga_clusters(adata, gex_cluster='leiden', tcr_cluster='cc_clone_id',
                       max_pvalue=0.05, min_cluster_size=5)
# writes obs['conga_cluster']  (categorical, NaN for non-hits)
print(adata.uns['conga_cluster']['n_clusters'], 'CoNGA clusters')

tab = ov.airr.conga_cluster_table(adata)        # tidy per-cluster table
print(tab.head(10).to_string(index=False))      # conga_cluster, n_cells, gex_cluster, tcr_cluster

# antigen composition of the largest CoNGA clusters
top = adata.obs['conga_cluster'].value_counts().head(8).index
sub = adata[adata.obs['conga_cluster'].isin(top)]
print(pd.crosstab(sub.obs['conga_cluster'], sub.obs['antigen_species']))
```

## 3. TCR clumping vs a recombination background

```python
# subset to a balanced clonotype set FIRST — clumping is the slowest step
dom_epitopes = ['A0201_GILGFVFTL_Flu-MP_Influenza',
                'A1101_IVTDFSVIK_EBNA-3B_EBV',
                'A0301_KLGGALQAK_IE-1_CMV',
                'A1101_AVFDRKSDAK_EBNA-3B_EBV']
dom = adata[adata.obs['antigen'].isin(dom_epitopes)].copy()
ov.airr.define_clonotypes(dom)            # re-derive clone_id on the subset

# recombination null (default) — convergence beyond random V(D)J recombination
clump = ov.airr.tcr_clumping(dom, radius=12, sequence='aa',
                             background='recombination', n_permutations=200,
                             min_clump_size=3, seed=0)
print(dom.uns['tcr_clump'])               # n_clumping_clonotypes, n_clumps
print(clump.head(10).to_string(index=False))  # clone_id, n_close, expected, pvalue, pvalue_adj, clump_id

ov.airr.tcr_clumping_plot(clump, top_n=15, title='TCR clumping — observed vs expected')
plt.show()

# V/J-aware permutation null — the more conservative control
clump_vj = ov.airr.tcr_clumping(dom, radius=12, background='vj_permutation',
                                n_permutations=200, seed=0)

# tie clumps back to antigen
in_clump = dom.obs['tcr_clump_id'].notna()
print(f"cells in a TCR clump: {in_clump.sum()} / {dom.n_obs}")
print(pd.crosstab(dom.obs['tcr_clump_id'], dom.obs['antigen_epitope']))
```

## 4. HotSpot graph-vs-features

```python
# genes localized on the GEX graph
hot_gex = ov.airr.hotspot_features(adata, graph='gex', gex_rep='X_pca',
                                   n_neighbors=10, n_top_genes=200,
                                   n_permutations=100, seed=0)
print(hot_gex.head(12).to_string(index=False))  # feature, feature_type, autocorrelation, zscore, pvalue, pvalue_adj
ov.airr.hotspot_features_plot(hot_gex, top_n=20,
                              title='HotSpot — genes localized on the GEX graph')
plt.show()

# the TCR graph — CDR3 biochemical features are auto-added
hot_tcr = ov.airr.hotspot_features(adata, graph='tcr', n_neighbors=10,
                                   n_top_genes=120, n_permutations=100, seed=0)
print(hot_tcr[hot_tcr['feature_type'] == 'tcr_feature'].to_string(index=False))
print(hot_tcr[hot_tcr['feature_type'] == 'gene'].head(6).to_string(index=False))

# explicit features (var_names and/or numeric obs columns)
hot_sel = ov.airr.hotspot_features(adata, graph='gex', features=['GZMB', 'IL7R', 'TCF7'])
```

## 5. Synthesis — antigen specificity -> CoNGA coupling -> effector state

```python
# CoNGA score stratified by antigen species
score_by_ag = ov.airr.conga_score_summary(adata, groupby='antigen_species')
print(score_by_ag)            # n_cells, mean_conga_score, hit_fraction

# marker expression — CoNGA hits vs non-hits
markers = ['GZMB', 'GZMA', 'PRF1', 'NKG7', 'CCL5', 'GZMK',
           'IL7R', 'CCR7', 'SELL', 'TCF7']
mean_expr = ov.airr.expression_by_group(adata, genes=markers,
                                        groupby='conga_hit').round(3)
print(mean_expr)              # genes x {CoNGA hit, not a hit}

# marker bar plot
fig, ax = plt.subplots(figsize=(7, 4.2))
mean_expr.plot(kind='bar', ax=ax, color=['#D1495B', '#9AA7B0'], width=0.8)
ax.set(xlabel='', ylabel='mean log-norm expression',
       title='CD8 state markers — CoNGA hits vs non-hits')
ax.legend(frameon=False)
plt.xticks(rotation=0); plt.tight_layout(); plt.show()
```

## Three-panel synthesis figure

```python
fig, axes = plt.subplots(1, 3, figsize=(15, 4.4))
ov.pl.embedding(adata, basis='X_umap', color='antigen_species',
                frameon='small', title='Dextramer antigen', show=False, ax=axes[0])
ov.airr.conga_score_plot(adata, basis='X_umap', ax=axes[1], title='CoNGA score')
ov.pl.embedding(adata, basis='X_umap', color='GZMB', cmap='Reds',
                frameon='small', title='GZMB (effector)', show=False, ax=axes[2])
plt.tight_layout(); plt.show()
```

## Output-key inventory

| Function | Writes to `obs` | Writes to `uns` | Returns |
|---|---|---|---|
| `conga_score` | `conga_pvalue`, `conga_pvalue_adj`, `conga_score`, `conga_overlap` | `conga` (run summary) | `AnnData` |
| `conga_clusters` | `conga_cluster` (categorical) | `conga_cluster` (nested) | `AnnData` |
| `conga_cluster_table` | — | — | `pd.DataFrame` |
| `conga_score_summary` | — | — | `pd.DataFrame` |
| `expression_by_group` | — | — | `pd.DataFrame` (genes x groups) |
| `tcr_clumping` | `tcr_clump_pvalue`, `tcr_clump_id` | `tcr_clump` (run summary) | `pd.DataFrame` (per-clonotype) |
| `hotspot_features` | — | `hotspot` (incl. `['results']`) | `pd.DataFrame` (per-feature) |
