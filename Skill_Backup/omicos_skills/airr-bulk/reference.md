# Bulk AIRR-seq (TCR/BCR) — quick commands

## Load the cohort + define groups

```python
import omicverse as ov
import numpy as np, pandas as pd
import matplotlib.pyplot as plt
ov.plot_set()

# bundled 12-sample TCR-beta cohort (6 MS + 6 healthy)
immdata = ov.airr.load_example_immdata()
print(len(immdata.data), 'samples:', list(immdata.data))
immdata.meta                                        # Sample / Status / Sex / Age / Lane

# or a synthetic cohort (no download)
# immdata = ov.airr.simulate_immdata(n_samples=6, receptor='TCR', seed=0)

# case / control grouping keyed off the metadata Status column
cohort = ov.airr.cohort_groups(immdata, status_col='Status',
                               mapping={'MS': 'MS', 'C': 'Healthy'})
meta   = cohort['meta']                             # + a 'group' column
groups = cohort['groups']                           # {'MS': [...], 'Healthy': [...]}
ms, hc = groups['MS'], groups['Healthy']
```

## Repertoire exploration + CDR3-length spectratype

```python
explore = ov.airr.repertoire_summary(immdata, meta=meta)
# columns: unique_clonotypes / total_clones / group

spec = ov.airr.spectratype_bulk(immdata, groupby=groups)      # one column per group
# or a single pooled column:
# spec_ms = ov.airr.spectratype_bulk(immdata, samples=ms)

fig, ax = plt.subplots(figsize=(6, 3.5))
for g in spec.columns:
    s = spec[g].dropna()
    ax.plot(s.index, s.values, 'o-', label=g)
ax.set(xlabel='CDR3 length (aa)', ylabel='fraction of clones',
       title='CDR3-length spectratype')
ax.legend(frameon=False); plt.show()
```

## Clonality

```python
top   = ov.airr.clonality(immdata, method='top')              # cumulative top-clone prop
homeo = ov.airr.clonality(immdata, method='homeo')            # Rare..Hyperexpanded space
# also: method='clonal.prop', method='rare'

homeo_by_group = ov.airr.summarize_by_group(
    homeo, group=meta.set_index('Sample')['group'], agg='mean')
homeo_by_group.plot(kind='barh', stacked=True, colormap='viridis')
plt.show()
```

## Diversity — Chao1 / D50 / Hill profile / rarefaction

```python
# Chao1 richness
chao1 = ov.airr.repertoire_diversity(immdata, method='chao1')
chao1 = chao1.join(meta.set_index('Sample')[['group']])
ov.airr.summarize_by_group(chao1, group='group', value='Estimator',
                           agg=['mean', 'std'])

# D50 — clones to cover 50% of the repertoire
d50 = ov.airr.repertoire_diversity(immdata, method='d50')
d50 = d50.join(meta.set_index('Sample')[['group']])

# box plots
fig, axes = plt.subplots(1, 2, figsize=(8.5, 3.5))
ov.airr.group_box_plot(chao1, value='Estimator', group='group',
                       order=['Healthy', 'MS'], ax=axes[0], title='Chao1 richness')
ov.airr.group_box_plot(d50, value='Clones', group='group',
                       order=['Healthy', 'MS'], ax=axes[1], title='D50')
plt.tight_layout(); plt.show()

# Hill-number diversity profile (qD across orders q)
hill = ov.airr.repertoire_diversity(immdata, method='hill')
hill = hill.merge(meta[['Sample', 'group']], on='Sample')
hill_profile = ov.airr.summarize_by_group(
    hill, group=['group', 'Q'], value='Value', agg='mean', pivot='group')
hill_profile.columns = hill_profile.columns.droplevel(0)

# rarefaction curves
raref = ov.airr.repertoire_diversity(immdata, method='raref')
raref = raref.merge(meta[['Sample', 'group']], on='Sample')   # Size / Mean columns
```

## Repertoire overlap + public clonotypes

```python
# pairwise sample x sample overlap matrix
overlap = ov.airr.repertoire_overlap_bulk(immdata, method='public')
# also: method='jaccard' | 'morisita' | 'overlap' | 'tversky' | 'cosine'

# embed + cluster the overlap matrix
ov_res = ov.airr.overlap_analysis(overlap.fillna(0.0), method='mds+hclust', k=2)
ov.airr.gene_usage_analysis_plot(ov_res, title='Repertoire-overlap MDS')
plt.show()

# public-clonotype table — Samples column = sharing level
pubrep = ov.airr.public_clonotypes(immdata, col='aa+v')
shared = pubrep['Samples'].value_counts().sort_index()
print('clonotypes in all 12 samples:', (pubrep['Samples'] == 12).sum())
```

## Public-repertoire workflow (build / filter / compare / statistics)

```python
# filter to a metadata subset
pr_ms = ov.airr.public_repertoire(immdata, col='aa+v', filter_by={'Status': 'MS'})
pr_hc = ov.airr.public_repertoire(immdata, col='aa+v', filter_by={'Status': 'C'})

# within-group incidence statistics
ms_stats = ov.airr.public_repertoire(immdata, col='aa+v',
                                     filter_by={'Status': 'MS'}, statistics=True)
shared_within_ms = ms_stats['statistics']

# compare two public repertoires clonotype-by-clonotype
cmp = ov.airr.public_repertoire(immdata, col='aa+v',
                                filter_by={'Status': 'MS'}, compare_to=pr_hc)
comparison = cmp['comparison']            # public in BOTH groups; Quant.x / Quant.y
```

## V-gene usage — univariate delta + multivariate analysis

```python
gene_usage = ov.airr.gene_usage_bulk(immdata, gene='hs.trbv', norm=True)
# BCR: gene='hs.ighv'; J segments: 'hs.trbj' / 'hs.ighj'

# univariate: signed case-minus-control delta
gu_diff = ov.airr.differential_gene_usage(
    gene_usage, groups=groups, case='MS', control='Healthy')
top_diff = gu_diff.reindex(gu_diff['delta'].abs().sort_values().index[-12:])

# multivariate: JS distance + MDS embedding + clustering + Kruskal-Wallis
gu_res = ov.airr.gene_usage_analysis(
    gene_usage, distance='js', reduction='mds', cluster='hclust', k=2,
    groups=dict(zip(meta['Sample'], meta['group'])))
# gu_res keys: distance / embedding / clusters / kruskal
ov.airr.gene_usage_analysis_plot(gu_res, title='TRBV-usage MDS (JS distance)')
plt.show()
kw = gu_res['kruskal']                    # per-gene statistic / p_value
```

## CDR3 k-mer composition + sequence-logo motif

```python
kmers = ov.airr.kmer_analysis(immdata, k=5, col='aa')         # k-mer x sample table
kmer_total = kmers.set_index('Kmer').sum(axis=1).sort_values(ascending=False)

pfm = ov.airr.kmer_motif(kmers, method='freq')                # position frequency matrix
pwm = ov.airr.kmer_motif(kmers, method='wei')                 # position weight (log2)

fig, axes = plt.subplots(1, 2, figsize=(13, 4))
ov.airr.kmer_motif_plot(pfm, ax=axes[0], title='5-mer PFM')
ov.airr.kmer_motif_plot(pwm, ax=axes[1], title='5-mer PWM (log2 weight)')
plt.tight_layout(); plt.show()
```

## CDR3 amino-acid physicochemical profile

```python
# multi-property table for one sample
prop_table = ov.airr.cdr3_aa_properties(
    immdata, sample='MS1', property=['hydropathy', 'charge', 'volume'],
    max_len=18, align='left')

# single-property profile + plot
for prop in ['hydropathy', 'charge', 'volume']:
    prof = ov.airr.cdr3_aa_properties(immdata, sample='MS1', property=prop,
                                      max_len=18, align='left')
    ov.airr.cdr3_aa_profile_plot(prof, title=f'MS1 CDR3 {prop}')

# raw per-position amino-acid composition (property=None)
comp = ov.airr.cdr3_aa_properties(immdata, sample='MS1', max_len=18, align='left')
ov.airr.cdr3_aa_profile_plot(comp, title='MS1 CDR3 composition')

# property profile averaged per cohort group
hyd = ov.airr.cdr3_aa_properties_by_group(
    immdata, groups=groups, property='hydropathy', max_len=18)
```

## Antigen-specificity database annotation

```python
# real VDJdb — ~132k human TCR-epitope records
vdjdb = ov.datasets.vdjdb_reference()
vdjdb_trb = vdjdb[vdjdb['gene'] == 'TRB'].copy()      # match the bulk TCR-beta chain

ann = ov.airr.annotate_antigen_bulk(immdata, db=vdjdb_trb,
                                    data_col='CDR3.aa', db_col='cdr3_aa')
# annotate=True (default): adds Epitope / Antigen / Species / total_clones
print(ann.attrs['n_matched'], 'of', ann.attrs['n_query'],
      f"unique CDR3.aa  ({ann.attrs['hit_rate']:.1%} hit rate)")

# antigen load summary
load = ov.airr.antigen_load_summary(ann, sample_cols=hc + ms, groups=groups)
load['by_species']          # total annotated clones per antigen species
load['species_by_sample']   # species x sample matrix
load['by_group']            # per-group antigen load

# database via format string + path:
# ann = ov.airr.annotate_antigen_bulk(immdata, db='vdjdb', db_path='vdjdb.tsv')
# ann = ov.airr.annotate_antigen_bulk(immdata, db='mcpas', db_path='McPAS-TCR.csv')
```

## Clonal tracking

```python
# follow the 10 most-abundant clonotypes of patient MS1 across the whole cohort
track = ov.airr.track_clonotypes(immdata, which=('MS1', 10), col='aa', norm=True)
track_mat = track.set_index('CDR3.aa')[hc + ms]       # frequency per sample

fig, ax = plt.subplots(figsize=(7, 3.8))
im = ax.imshow(track_mat.values, cmap='rocket_r', aspect='auto')
ax.set_xticks(range(track_mat.shape[1]))
ax.set_xticklabels(track_mat.columns, rotation=90, fontsize=7)
ax.set_yticks(range(track_mat.shape[0]))
ax.set_yticklabels(track_mat.index, fontsize=7)
plt.colorbar(im, ax=ax, label='frequency'); plt.show()
```

## Cross-group reduction helper

```python
# generic group-and-aggregate — group is a column name or an index-aligned Series
ov.airr.summarize_by_group(chao1, group='group', value='Estimator',
                           agg=['mean', 'std'])
ov.airr.summarize_by_group(homeo, group=meta.set_index('Sample')['group'],
                           agg='mean')
# pivot a group level into columns (the wide hill_profile layout)
ov.airr.summarize_by_group(hill, group=['group', 'Q'], value='Value',
                           agg='mean', pivot='group')

# cluster-vs-group agreement (e.g. did overlap MDS recover the disease labels?)
purity, agree = ov.airr.cluster_purity(ov_res['clusters'],
                                       pd.Series(cohort['sample_to_group']))
```
