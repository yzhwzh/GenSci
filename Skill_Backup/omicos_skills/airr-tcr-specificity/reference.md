# TCR specificity — quick commands

## Load + align ground truth

```python
import omicverse as ov
import numpy as np, pandas as pd
ov.plot_set()

adata = ov.datasets.airr_tcr_antigen()      # 6500 CD8+ T cells, dextramer truth
# obs: VDJ_1_* = beta chain, VJ_1_* = alpha chain;
#      antigen / antigen_epitope / antigen_species / is_antigen_bound

# TCRdist + GLIPH2 are O(n^2) — subsample for an interactive run
np.random.seed(0)
sub_idx = np.random.choice(adata.n_obs, 1200, replace=False)
subset = adata[sub_idx].copy()

# CDR3 cleaning silently drops a few malformed-junction cells:
# build the mask + slice the truth vector with the SAME mask
keep = ov.airr.usable_cdr3_mask(subset, chain='beta')
truth_epi = subset.obs.loc[keep, 'antigen_epitope'].astype(str).to_numpy()
truth_sp  = subset.obs.loc[keep, 'antigen_species'].astype(str).to_numpy()
```

## TCRdist distance + embedding

```python
D, tcr_df = ov.airr.tcrdist(subset, chain='beta', cdr3_weight=3.0)
# D        : (n, n) distance matrix
# tcr_df   : columns cdr3_b_aa, v_b, j_b, cdr3_a_aa, v_a, j_a, count
#            (row order matches D)

# diagnostic — same-epitope pairs should pile up at low TCRdist
iu = np.triu_indices_from(D, k=1)
same = truth_epi[iu[0]] == truth_epi[iu[1]]
print('all-pairs   median', np.median(D[iu]))
print('same-epitope median', np.median(D[iu][same]))

# 2-D MDS layout (use method='tsne' for t-SNE)
emb = ov.airr.tcrdist_embedding(D, method='mds', n_components=2, random_state=0)
```

## Distance-based clustering (reuse the matrix)

```python
# fixed-radius neighbourhoods — conservative, leaves singletons as -1
nb = ov.airr.tcr_neighbors(D, radius=18.0, df=tcr_df, min_cluster_size=2)
nb_lab = nb['labels']
# dict keys: labels, n_neighbors, df, distance, radius

# agglomerative hierarchy — assigns every TCR
hc = ov.airr.tcr_cluster(D, t=24.0, criterion='distance',
                         method='average', df=tcr_df)
hc_lab = hc['labels']
# dict keys: labels, linkage, df, distance
```

## Fast clustering — GIANA / clusTCR

```python
# GIANA — Atchley-factor + truncated-SVD encoding, link same-V within thr
gi = ov.airr.giana_cluster(subset, chain='beta', thr=7.0,
                           n_components=16, n_pos=8, require_same_v=True)
gi_lab = gi['labels']            # dict keys: labels, embedding, df

# clusTCR — kNN graph + greedy-modularity communities
cc = ov.airr.clustcr_cluster(subset, chain='beta', n_neighbors=8,
                             n_pos=8, resolution=1.0)
cc_lab = cc['labels']            # dict keys: labels, features, df
```

## GLIPH2 specificity groups

```python
groups = ov.airr.specificity_groups(subset, chain='beta')   # pygliph backend
# dict keys: motif_enrichment, global_enrichment, connections,
#            cluster_properties, cluster_list, parameters

cp = groups['cluster_properties']            # convergence-group table
# columns include: type (local|global), tag (motif), cluster_size,
#                  fisher.score, OvE, total.score
top = cp.sort_values('total.score').head(8)  # smaller total.score = stronger
print(len(groups['connections']), 'TCR-TCR edges')
```

## Meta-clonotypes

```python
# split foreground (antigen-bound) vs an UNRELATED background
bg = subset[subset.obs['antigen_species'] == 'unbound'].copy()
fg = subset[subset.obs['antigen_species'] != 'unbound'].copy()

mc = ov.airr.meta_clonotypes(
    fg, chain='beta', background=bg,
    radii=(0, 12, 24, 36, 48),
    max_background_rate=0.0001,
    min_neighbors=2, add_motif=True,
)
# columns: centroid_cdr3, v_gene, j_gene, radius,
#          n_neighbors, background_rate, motif
print(mc.sort_values('n_neighbors', ascending=False).head())
```

## CDR3 motif logos

```python
import matplotlib.pyplot as plt

flu = subset[subset.obs['antigen_epitope'] == 'GILGFVFTL'].copy()

# information-content logos side by side
fig, axes = plt.subplots(1, 2, figsize=(11, 2.8))
ov.airr.cdr3_logo(subset, chain='beta', ax=axes[0],
                  title='Whole repertoire - beta CDR3')
ov.airr.cdr3_logo(flu, chain='beta', ax=axes[1],
                  title='Influenza-MP binders - beta CDR3')
plt.tight_layout(); plt.show()

# background-subtracted (log2 enrichment) logo
ov.airr.cdr3_logo_background(
    flu, subset, chain='beta', pseudocount=0.001,
    title='Influenza-MP vs whole repertoire (log2 enrichment)')
plt.tight_layout(); plt.show()
```

## Antigen-database annotation (VDJdb / McPAS / IEDB)

```python
ref = ov.datasets.vdjdb_reference()          # ~132k human VDJdb records
# columns: gene, cdr3_aa, v_call, j_call, antigen_epitope,
#          antigen_gene, antigen_species, mhc, mhc_class, vdjdb_score
ref = ref.rename(columns={'antigen_epitope': 'epitope',
                          'antigen_gene': 'antigen'})

# exact CDR3 match — broad hypothesis sweep
ann = ov.airr.annotate_antigen(subset, reference=ref, chain='beta',
                               max_distance=0.0)
hit = ann['antigen'].notna()
print(f'{hit.sum()} / {len(ann)} TCRs matched a VDJdb record')

# V-gene-constrained — high precision, low coverage
ann_v = ov.airr.annotate_antigen(subset, reference=ref, chain='beta',
                                 match_v=True, max_distance=0.0)

# within-distance fuzzy match — recovers near-miss TCRs
ann_fuzzy = ov.airr.annotate_antigen(subset, reference=ref, chain='beta',
                                     max_distance=12.0, gap_penalty=4.0)
```

## Invariant (MAIT / iNKT) detection

```python
# rule-based on the alpha (VJ) chain:
#   MAIT  - TRAV1-2 + TRAJ33 / TRAJ12 / TRAJ20
#   iNKT  - TRAV10 / TRAV24 + TRAJ18
subset = ov.airr.detect_invariant(subset, key_added='invariant_tcell',
                                  require_j=True)
print(subset.obs['invariant_tcell'].value_counts())
# conventional / MAIT / iNKT / unknown
```

## Validation against the antigen ground truth

```python
# per-cluster purity table + size-weighted mean
nb_tab, nb_wmp = ov.airr.cluster_purity(nb_lab, truth_epi)
# nb_tab columns: cluster, size, top_epitope, purity
print('tcr_neighbors weighted-mean purity', round(nb_wmp, 3))

# GLIPH2 group purity
gliph_tab = ov.airr.specificity_group_purity(
    groups, subset, truth_col='antigen_epitope', chain='beta')
# columns: tag, n_cdr3, top_epitope, purity
print('GLIPH2 mean group purity', round(gliph_tab['purity'].mean(), 3))

# database-call agreement with the dextramer truth
agree = ov.airr.label_agreement(ann['epitope'], truth_epi)
# dict: n_total, n_compared, n_agree, agreement
print(f"{agree['n_agree']}/{agree['n_compared']} agree "
      f"({100*agree['agreement']:.0f}%)")

# benchmark every clusterer in one table
summary = ov.airr.benchmark_clustering(
    {'tcr_neighbors': nb_lab, 'tcr_cluster': hc_lab,
     'giana': gi_lab, 'clustcr': cc_lab}, truth_epi).round(3)
print(summary)   # method, n_clusters, n_clustered, weighted_purity
```

## Recommended workflow (synthesis)

```python
# 1. TCRdist once — the shared substrate + a direct diagnostic
D, tcr_df = ov.airr.tcrdist(subset, chain='beta', cdr3_weight=3.0)

# 2. Cluster — tcr_cluster/tcr_neighbors for a focused study,
#    giana_cluster when the repertoire is large
hc = ov.airr.tcr_cluster(D, t=24.0, df=tcr_df)

# 3. GLIPH2 — the interpretable layer (each group ships its CDR3 motif)
groups = ov.airr.specificity_groups(subset, chain='beta')

# 4. meta_clonotypes — reusable, radius-calibrated specificity probes
mc = ov.airr.meta_clonotypes(fg, background=bg, add_motif=True)

# 5. logos — visualise the top groups
ov.airr.cdr3_logo_background(flu, subset, chain='beta')

# 6. annotate_antigen vs VDJdb — name the antigen (use match_v=True)
ann = ov.airr.annotate_antigen(subset, reference=ref, match_v=True)

# 7. detect_invariant — flag MAIT/iNKT before interpreting specificity
subset = ov.airr.detect_invariant(subset)
```
