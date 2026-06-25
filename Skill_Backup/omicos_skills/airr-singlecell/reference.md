# Single-cell AIRR (TCR/BCR) — quick commands

## Load and bridge the receptor data

```python
import omicverse as ov
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
ov.plot_set()

# demo: Wu 2020 scTCR + GEX atlas — GEX in .X, receptor contigs in obsm['airr']
adata = ov.datasets.airr_singlecell()

# bridge obsm['airr'] (scirpy awkward array) -> per-cell VJ_1/VJ_2/VDJ_1/VDJ_2 obs schema
adata = ov.airr.from_airr_array(adata)
print(adata.obs['receptor_type'].value_counts())

# --- for your own data, use the matching reader instead ---
# adata = ov.airr.read_10x_vdj('filtered_contig_annotations.csv')  # 10x V(D)J CSV
# adata = ov.airr.read_10x_vdj('airr_rearrangement.tsv')           # 10x AIRR TSV
# adata = ov.airr.read_airr(['tra.tsv', 'trb.tsv'])                # AIRR TSV(s)
# adata = ov.airr.read_tracer(contig_df, column_map={'cell':'cell_id'})
```

## Chain QC and the usable-cell filter

```python
ov.airr.chain_qc(adata)
# obs['chain_pairing']: single pair / orphan VJ / orphan VDJ / multichain / no IR
print(adata.obs['chain_pairing'].value_counts())
print(adata.obs['receptor_subtype'].value_counts().head(3))

# keep cells with a usable receptor; drop multichain doublets + no IR
usable = ['single pair', 'orphan VJ', 'orphan VDJ']
tcr = adata[adata.obs['chain_pairing'].isin(usable)].copy()
print(f'usable TCR cells: {tcr.n_obs} / {adata.n_obs}')
```

## Clonotype definition — exact vs distance clusters

```python
# exact identity — the primary clone_id for TCR data
ov.airr.define_clonotypes(tcr)                       # obs['clone_id'], obs['clone_id_size']
print('exact clonotypes:', tcr.uns['clonotype']['n_clonotypes'])
print('largest clone   :', int(tcr.obs['clone_id_size'].max()))

# distance-based clusters — convergent / mutated receptors (sensitivity check)
ov.airr.define_clonotype_clusters(tcr, metric='hamming', cutoff=1)
print('distance clusters:', tcr.uns['clonotype_clusters']['n_clusters'])

# nucleotide-level clonotypes (stricter) if needed
# ov.airr.define_clonotypes(tcr, sequence='nt', key_added='clone_id_nt')
```

## Clonal expansion

```python
ov.airr.clonal_expansion(tcr)                        # obs['clonal_expansion']
print(tcr.obs['clonal_expansion'].value_counts())    # 1 (single) / 2 / 3 / >= 4

# expanded fraction per tissue
ov.airr.clonal_expansion_plot(tcr, groupby='source')
plt.show()
```

## Clonotype network

```python
ov.airr.clonotype_network(tcr, min_cells=2)          # hide singletons
print('expanded clonotypes drawn:', tcr.uns['clonotype_network']['n_components'])
# coords -> obsm['X_clonotype_network']

ov.airr.clonotype_network_plot(tcr, color='clonal_expansion',
                               title='Clonotype network (expanded clones)')
plt.show()
ov.airr.clonotype_network_plot(tcr, color='source')  # recolour same layout
plt.show()
```

## Repertoire diversity, overlap, V(D)J usage, spectratype

```python
# alpha diversity — metric may be a list -> one column each
div = ov.airr.alpha_diversity(
    tcr, groupby='source',
    metric=['normalized_shannon', 'gini_simpson', 'd50'],
)
print(div.round(3))                                  # n_cells, n_clonotypes + metrics

# repertoire overlap across patients
mat = ov.airr.repertoire_overlap(tcr, groupby='patient', metric='jaccard')
ov.airr.repertoire_overlap_plot(tcr, groupby='patient', metric='jaccard')
plt.show()

# V(D)J gene usage — TRBV (beta-chain V) per tissue
ov.airr.vdj_usage_plot(tcr, gene='v', chain='VDJ_1', groupby='source', top=12)
plt.show()

# spectratype — CDR3-length distribution
spec = ov.airr.spectratype(tcr, groupby='source', chain='VDJ_1')
ov.airr.spectratype_plot(tcr, groupby='source', chain='VDJ_1')
plt.show()
```

## Clonotype imbalance and modularity

```python
# per-clone Fisher exact test: which clones are skewed between compartments
imb = ov.airr.clonotype_imbalance(tcr, groupby='source',
                                  case='Tumor', control='Blood')
print(f"significant (padj<0.05): {int((imb['pvalue_adj'] < 0.05).sum())}")
print(imb.head(8).round(3))   # n_case, n_control, log2_fold_change, pvalue, pvalue_adj

# transcriptional coherence per clone
mod = ov.airr.clonotype_modularity(tcr, cluster_key='cell_type')
mod_exp = mod[mod['size'] >= 3]
print('mean modularity (size>=3):', mod_exp['modularity_score'].mean().round(3))
print(mod_exp.head())          # size, modularity_score, dominant_cluster
```

## CDR3 logos

```python
# whole-repertoire CDR3 beta logo — only the conserved C..F termini stand out
ax = ov.airr.cdr3_logo(tcr, chain='beta', kind='information')
plt.show()

# single expanded clonotype — collapses to one exact CDR3 sequence
top_clone = tcr.obs['clone_id'].value_counts().index[0]
sub = tcr[tcr.obs['clone_id'] == top_clone]
ax = ov.airr.cdr3_logo(sub, chain='beta', kind='information')
plt.show()
```

## VDJdb antigen-specificity annotation

```python
ref = ov.datasets.vdjdb_reference()
ref_trb = ref[ref['gene'] == 'TRB']          # match the beta chain against human TRB
print('VDJdb TRB records:', len(ref_trb))

# exact CDR3 matching (max_distance=0); key_added='' writes bare obs columns
ov.airr.annotate_antigen(tcr, reference=ref_trb, chain='beta', key_added='')
n_beta = int(ov.airr.usable_cdr3_mask(tcr, chain='beta').sum())
n_hit  = int(tcr.obs['epitope'].notna().sum())
print(f'matched {n_hit} / {n_beta} beta-chain cells to a VDJdb epitope')
print(tcr.obs['epitope'].value_counts().head(8))

# relax to near-matching to raise recall (lower-confidence candidates)
# ov.airr.annotate_antigen(tcr, reference=ref_trb, chain='beta',
#                          max_distance=1, key_added='')
```

## MAIT / iNKT detection

```python
ov.airr.detect_invariant(tcr)                # obs['invariant_tcell']
print(tcr.obs['invariant_tcell'].value_counts())   # conventional / MAIT / iNKT / unknown

# looser V-gene-only rule
# ov.airr.detect_invariant(tcr, require_j=False)    # MAIT-like / iNKT-like
```

## The central analysis — receptor x transcriptome

```python
# which transcriptional states are clonally expanded?
ct_exp = ov.airr.clonal_expansion_composition(tcr, groupby='cell_type')
print(ct_exp.round(3))        # rows sorted by '>= 4' fraction — top = most expanded

# stacked-bar of expansion across states
fig, ax = plt.subplots(figsize=(7, 4.5))
ct_exp.plot(kind='bar', stacked=True, ax=ax, colormap='viridis', width=0.82)
ax.set_ylabel('fraction of cells'); ax.set_xlabel('transcriptomic state')
plt.tight_layout(); plt.show()

# project clone size onto the transcriptome UMAP
adata.obs['clone_size'] = np.nan
adata.obs.loc[tcr.obs_names, 'clone_size'] = tcr.obs['clone_id_size'].values
ov.pl.embedding(adata, basis='X_umap_orig', color='clone_size',
                cmap='Reds', frameon='small',
                title='Clone size on the transcriptome UMAP', show=False)
plt.show()
```

## Full single-cell AIRR recipe (condensed)

```python
import omicverse as ov

adata = ov.datasets.airr_singlecell()                 # load
adata = ov.airr.from_airr_array(adata)                # bridge obsm['airr']
ov.airr.chain_qc(adata)                               # chain QC
tcr = adata[adata.obs['chain_pairing'].isin(
    ['single pair', 'orphan VJ', 'orphan VDJ'])].copy()

ov.airr.define_clonotypes(tcr)                        # exact clonotypes
ov.airr.clonal_expansion(tcr)                         # expansion bins
ov.airr.clonotype_network(tcr, min_cells=2)           # network layout

ov.airr.alpha_diversity(tcr, groupby='source',
                        metric=['normalized_shannon', 'd50'])
ov.airr.repertoire_overlap(tcr, groupby='patient', metric='jaccard')
ov.airr.vdj_usage(tcr, gene='v', chain='VDJ_1', groupby='source')

ov.airr.clonotype_imbalance(tcr, groupby='source', case='Tumor', control='Blood')
ov.airr.clonotype_modularity(tcr, cluster_key='cell_type')
ov.airr.detect_invariant(tcr)

ref = ov.datasets.vdjdb_reference()
ov.airr.annotate_antigen(tcr, reference=ref[ref['gene'] == 'TRB'],
                         chain='beta', key_added='')
ov.airr.clonal_expansion_composition(tcr, groupby='cell_type')   # the punchline
```
