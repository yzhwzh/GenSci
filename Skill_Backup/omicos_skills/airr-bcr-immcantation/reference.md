# BCR / IgH repertoire — quick commands

## Load + productivity filter

```python
import omicverse as ov
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
ov.plot_set()

bcr = ov.datasets.airr_bcr()                        # Laserson 2014 IgH, AIRR format
print(bcr.shape, bcr['sample_id'].value_counts().to_dict())

db = bcr[bcr['productive'] == 'T'].copy()           # keep productive rearrangements
print(f"productive: {len(db)}  ({len(bcr) - len(db)} dropped)")

# coarse naive-vs-switched label
iso = ov.airr.isotype_class(db, mapping={'IGHM': 'naive', 'IGHD': 'naive',
                                         'IGHG': 'switched', 'IGHA': 'switched'})
```

## Immunoglobulin gene usage

```python
# V-family / J-gene usage across the repertoire
usage_v = ov.airr.bcr_gene_usage(db, gene='v_call', mode='family')
usage_j = ov.airr.bcr_gene_usage(db, gene='j_call', mode='gene')

# usage stratified by isotype — wide gene x isotype matrix
v_by_iso = ov.airr.bcr_gene_usage(db, gene='v_call', mode='family',
                                  groups='c_call', pivot=True)

# clone-weighted usage — each clone counts once (needs clone_id)
usage_cw = ov.airr.bcr_gene_usage(db, gene='v_call', mode='family',
                                  clone='clone_id')
```

## Germline reconstruction (fresh, from a real IMGT reference)

```python
# Skip this when the AIRR table already ships germline_alignment columns
# (ov.datasets.airr_bcr() does). The pydowser bundled reference is a
# PLACEHOLDER — use a downloaded complete IMGT V/D/J set for production.
import pydowser
references = pydowser.readIMGT('/path/to/IMGT/human/vdj')
db = ov.airr.reconstruct_germlines(db, references=references)
# adds germline_alignment / germline_alignment_d_mask
```

## Distance-to-nearest threshold + clonal clustering

```python
# 1) distance-to-nearest distribution + automatic threshold
threshold, db_dist = ov.airr.distance_threshold(db, model='ham', first=True)
dist = db_dist['dist_nearest'].dropna()
print(f"clonal threshold: {threshold:.3f}")

# ALWAYS plot — the histogram must be bimodal with the threshold in the valley
fig, ax = plt.subplots(figsize=(5, 3))
ax.hist(dist, bins=40, color='#4C72B0', edgecolor='white')
ax.axvline(threshold, color='#C44E52', ls='--', lw=2)
ax.set_xlabel('Hamming distance to nearest neighbour'); plt.show()

# 2) hierarchical clonal clustering (complete linkage keeps clones tight)
clones = ov.airr.clonal_clustering(
    db.drop(columns=['clone_id']),                  # drop pre-existing clone_id
    method='hierarchical', threshold=threshold, linkage='complete',
)
sizes = clones['clone_id'].value_counts()
print(f"clones: {clones['clone_id'].nunique()}  "
      f"singletons: {(sizes == 1).sum()}  expanded(>=3): {(sizes >= 3).sum()}")

# alternatives:
#   ov.airr.clonal_clustering(db, method='identical')       # identical junctions
#   ov.airr.clonal_clustering(db, method='spectral')        # adaptive threshold
```

## Clone-timepoint distribution

```python
tp = ov.airr.clone_timepoint_distribution(clones, min_size=8)
day7_frac = tp.attrs['timepoint_share']['+7d']      # day-7 share of big clones
```

## Clonal abundance + Hill diversity

```python
# rank-abundance with bootstrap CI, rarefied to a common depth
abund, abund_df = ov.airr.clonal_abundance(
    clones, clone='clone_id', group='sample_id',
    nboot=200, seed=0, as_curve_data=True)
ax = ov.airr.clonal_abundance_plot(abund, figsize=(5, 3.2),
                                   title='Clonal rank-abundance')
plt.show()

# Hill diversity profile — q=0 richness, q=1 Shannon, q=2 Simpson
div = ov.airr.hill_diversity(clones, group='sample_id',
                             min_q=0, max_q=4, step_q=0.25)
dtab = div.diversity                                 # tidy q / d / d_lower / d_upper

fig, ax = plt.subplots(figsize=(5, 3.2))
for name, sub in dtab.groupby('sample_id'):
    sub = sub.sort_values('q')
    ax.plot(sub['q'], sub['d'], label=name)
    ax.fill_between(sub['q'], sub['d_lower'], sub['d_upper'], alpha=0.2)
ax.set_xlabel('diversity order q'); ax.set_ylabel('Hill diversity')
ax.legend(); plt.show()
```

## Somatic hypermutation

```python
# whole-V scalar SHM frequency
mut = ov.airr.mutation_analysis(clones, frequency=True, combine=True)
mut = mut.rename(columns={'mu_freq': 'shm_freq'})
print(f"mean SHM: {mut['shm_freq'].mean():.3f}")

# split by timepoint / isotype
by_time = ov.airr.summarize_by_group(mut['shm_freq'], group=mut['sample_id'],
                                     agg='mean')['shm_freq']
by_iso = ov.airr.summarize_by_group(mut['shm_freq'], group=mut['c_call'],
                                    agg='mean')['shm_freq']

# region-split — one R / one S column per IMGT V sub-region
mut_reg = ov.airr.mutation_analysis(clones, frequency=True,
                                    combine=False, region='v')
regions = ['fwr1', 'cdr1', 'fwr2', 'cdr2', 'fwr3']
reg_freq = ov.airr.mutation_by_region(mut_reg, regions=regions)

# region SHM for a sub-population (e.g. class-switched cells)
switched = mut_reg['c_call'].isin(['IGHG', 'IGHA'])
sw_freq = ov.airr.mutation_by_region(mut_reg, regions=regions, subset=switched)
```

## SHM targeting model

```python
# 5-mer mutability + substitution model, fitted from the data
tmodel = ov.airr.shm_targeting(clones, minNumMutations=20,
                               minNumSeqMutations=200)
mutability = pd.Series(tmodel.mutability, index=tmodel.mut_names).dropna()
print(mutability.sort_values(ascending=False).head(8))   # most-mutable 5-mers
```

## BASELINe selection-pressure

```python
# run on EXPANDED clones (>=3 sequences) — singletons carry no SHM history
expanded = clones[clones['clone_id'].isin(sizes[sizes >= 3].index)].copy()

selection = ov.airr.baseline_selection(expanded, region='v').drop_duplicates()
# columns: region, baseline_sigma, baseline_ci_lower/upper, baseline_ci_pvalue
# Sigma < 0 (p<0.05) in FWRs = purifying selection; Sigma ~0 in CDRs = relaxed

# grouped by isotype class
expanded['isotype_class'] = ov.airr.isotype_class(expanded)
sel_grp = ov.airr.baseline_selection(expanded, group_by='isotype_class',
                                     region='v').drop_duplicates()

# FWR-vs-CDR contrast bar plot
piv = selection.set_index('region')['baseline_sigma']
reg = ['fwr1', 'fwr2', 'fwr3', 'cdr1', 'cdr2']
colors = ['#4C72B0' if r.startswith('fwr') else '#C44E52' for r in reg]
fig, ax = plt.subplots(figsize=(5, 3))
ax.bar(reg, [piv[r] for r in reg], color=colors)
ax.axhline(0, color='k', lw=0.8); ax.set_ylabel('BASELINe Sigma'); plt.show()
```

## B-cell lineage trees

```python
# pick moderately expanded clones (parsimony on the very largest is slow)
pick = sizes[(sizes >= 8) & (sizes <= 37)].index[:5]

# collapse_germlines: one consensus germline per clone (required by tree builders)
tree_in = ov.airr.collapse_germlines(
    clones[clones['clone_id'].isin(pick)].copy())

trees = ov.airr.lineage_trees(tree_in, build='pratchet')   # maximum parsimony
summary = pd.DataFrame({
    'clone_id':    trees['clone_id'],
    'n_tips':      [t.n_tip for t in trees['trees']],
    'tree_length': [round(sum(t.edge_length), 3) for t in trees['trees']],
})

# draw with pydowser
import pydowser
axes = pydowser.plotTrees(trees, scale=True, tip_labels=False, ncol=3)
plt.show()

# maximum-likelihood trees (calibrated branch lengths) — slower
trees_ml = ov.airr.lineage_trees(tree_in, build='pml')
```

## Measurable-evolution / trait-switch tests

```python
clones_fmt = ov.airr.lineage_trees(tree_in, build='pratchet', trait='c_call')

# trait-state-switch test (e.g. class-switch direction along the tree)
sw = ov.airr.lineage_tests(clones_fmt, method='switches',
                           trait='c_call', permutations=100)

# root-to-tip divergence-vs-time (measurable evolution)
corr = ov.airr.lineage_tests(clones_fmt, method='correlation', time='sample_id')
```

## Isotype / class-switch composition

```python
iso_frac = ov.airr.isotype_composition(clones, group='sample_id')
switched = iso_frac.attrs['switched_fraction']      # IgG+IgA fraction per timepoint

# stacked-bar of isotype composition
order_i = ['IGHD', 'IGHM', 'IGHA', 'IGHG']
fig, ax = plt.subplots(figsize=(4.5, 3))
bottom = np.zeros(len(iso_frac))
for iso in order_i:
    ax.bar(iso_frac.index, iso_frac[iso], bottom=bottom, label=iso)
    bottom += iso_frac[iso].values
ax.set_ylabel('fraction of sequences'); ax.legend(); plt.show()
```

## CDR3 amino-acid properties

```python
aap = ov.airr.aa_properties(clones, seq='junction', nt=True)
prop_cols = ['junction_aa_length', 'junction_aa_gravy',
             'junction_aa_charge', 'junction_aa_polarity']
by_iso_aa = ov.airr.summarize_by_group(aap[prop_cols], group=aap['c_call'],
                                       agg='mean')
```

## Ig genotyping + novel-allele inference

```python
import pytigger

# clean Homsap-prefixed / status-suffixed gene calls first
geno_in = ov.airr.normalize_gene_calls(clones, cols=('v_call', 'j_call'))

germline_ighv = pytigger.load_sample_germline_ighv()   # {allele: sequence}

# frequency-method genotype
genotype = ov.airr.infer_genotype(geno_in, germline_db=germline_ighv,
                                  method='frequency')
het = genotype[genotype['alleles'].str.contains(',')]  # heterozygous genes

# Bayesian alternative — better-calibrated at low depth
genotype_b = ov.airr.infer_genotype(geno_in, germline_db=germline_ighv,
                                    method='bayesian')

# novel-allele screen
novel = ov.airr.find_novel_alleles(geno_in, germline_ighv)
n_novel = int(novel['polymorphism_call'].notna().sum())
```
