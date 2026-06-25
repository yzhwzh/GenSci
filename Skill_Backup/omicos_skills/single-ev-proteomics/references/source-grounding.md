# Source grounding — `ov.single.ev`

Signatures and behaviour below were obtained by `inspect.signature`
against the installed `omicverse` package and by direct reads of
`omicverse/single/ev/{io,_qc,_preprocess,_cluster,_pseudobulk,_report,
plotting,annotations}.py`, cross-checked cell-by-cell against
`omicverse_guide/docs/Tutorials-single/t_single_ev.ipynb`.

## Module layout

`ov.single.ev` is a sub-package of `ov.single`. Public surface
(~35 callables) groups into: I/O (`io.py`), QC + preprocessing
(`_qc.py`, `_preprocess.py`), clustering (`_cluster.py`), pseudobulk
(`_pseudobulk.py`), reporting (`_report.py`), plotting
(`plotting.py`), MISEV / annotation (`annotations.py`).

## Inspected signatures — I/O & simulation

```text
read_ev_matrix(data, *, value_type='count', platform='generic',
               index_col=0, transpose=False, obs=None)
read_pba(data, *, platform='PBA', index_col=0, long_format=False,
         ev_col='ev_id', protein_col='protein', value_col='count', obs=None)
read_exoview(data, *, marker_cols=None, size_col=None, capture_col=None,
             sample_col=None, platform='ExoView')
read_digital_ev(data, *, platform='Simoa', index_col=0, threshold=0.0,
                capture_col=None, sample_col=None)
read_fcs(path, *, marker_cols=None, platform='FCS', sample='sample1')
read_nanofcm(data, *, marker_cols=None, size_col=None, sample_col=None,
             platform='NanoFCM')
simulate_ev(n_ev=1000, n_proteins=30, *, value_type='count', n_subpop=3,
            n_samples=2, sparsity=0.6, contaminant_frac=0.05, seed=0)
```

## Inspected signatures — QC, contamination, normalization

```text
qc(adata, *, min_proteins=2, min_total_signal=0.0, max_total_signal=None,
   max_signal_mad=5.0, min_ev_count=3, min_ev_frac=0.0,
   cap_high_signal=False, inplace=False)
detect_doublets(adata, *, n_mad=4.0, expected_doublet_rate=None,
                require_both=True, inplace=False)
contaminant_score(adata, *, lipoprotein_markers=None, albumin_markers=None,
                  organelle_markers=None, flag_quantile=0.9, inplace=False)
subtract_isotype(adata, *, isotype_markers=None, blank_obs_key=None,
                 blank_value=True, quantile=0.95, n_mad=3.0,
                 clip_negative=True, add_positivity=True, inplace=False)
purity_report(adata, *, groupby=None, value_type=None, threshold=0.0,
              key_added='ev_purity')
normalize(adata, *, method='auto', cofactor=5.0, pseudocount=1.0,
          size_factor=False, layer=None, key_added=None)
```

## Inspected signatures — MISEV, clustering, annotation

```text
misev_markers(*, category=None, flat=False)
classify_markers(adata, *, key_added='misev_category', extra_panels=None,
                 case_insensitive=True)
misev_report(adata, *, as_frame=False)
misev_marker_plot(adata, *, ax=None, figsize=(7, 4), title=...)
marker_enrichment(adata, *, markers, reference, background=None)
flowsom(adata, *, n_clusters=10, grid=(10, 10), n_epochs=20,
        linkage='ward', layer='scaled', use_rep=None, key_added='flowsom',
        random_state=0)
rank_markers(adata, *, groupby, method='wilcoxon', n_top=None,
             min_fraction=0.0)
annotate_ev_subtype(adata, *, tetraspanins=('CD9','CD63','CD81'),
                    value_type=None, threshold=0.0, key_added='ev_subtype')
tissue_of_origin(adata, *, marker_sets=None, groupby=None, value_type=None,
                 threshold=0.0, key_added='tissue_of_origin', min_score=0.0)
```

## Inspected signatures — co-expression & differential

```text
colocalization(adata, *, markers=None, value_type=None, threshold=0.0,
               max_order=2, min_count=1, method='fisher')
colocalization_plot(coloc, *, value='jaccard', cmap='magma', annot=True,
                    ax=None, figsize=(6.0, 5.0), title=None)
protein_combinations(adata, *, markers=None, condition_key=None,
                     value_type=None, threshold=0.0, min_ev=1,
                     max_markers=12, reference=None)
coexpression_network(adata, *, coloc=None, markers=None, weight='jaccard',
                     min_weight=0.1, padj_cutoff=0.05, as_dataframe=False)
differential_abundance(adata, *, condition_key, group_a, group_b,
                       method='wilcoxon')
differential_subpopulation(adata, *, condition_key, cluster_key,
                           group_a=None, group_b=None, sample_key=None)
subpopulation_abundance(adata, *, groupby, cluster_key, normalize=True)
pseudobulk(adata, *, sample_key, mode='sum', condition_key=None,
           layer=None, min_evs=1)
pseudobulk_de(pb, *, condition_key, group_a=None, group_b=None,
              method='moderated_t', log_transform=True)
ev_summary(adata, *, cluster_key=None, sample_key='sample',
           min_proteins=1, min_signal=0.0)
refresh_ev_metrics(adata)
```

Dataset loaders: `ov.datasets.ev_pba(dir='./data')`,
`ov.datasets.ev_masev(dir='./data')`,
`ov.datasets.ev_marker_reference(dir='./data')`.

## Write contract — `uns['ev']`

All EV-level state lives under `adata.uns['ev']`:

- the readers set `value_type` (`'count'` / `'intensity'` /
  `'binary'`) and `assay`;
- `qc` writes `uns['ev']['qc']` (`n_ev_in`, `n_ev_out`,
  `n_ev_removed`, `n_proteins_in`, `n_proteins_out`,
  `high_signal_cut`);
- `contaminant_score` writes `uns['ev']['contaminant']` (`purity`,
  `markers_found`, per-marker scores);
- `normalize` writes `uns['ev']['normalize']['method']`.

Per-EV columns in `obs`: `n_proteins` (the detected-protein-count
stratification variable), total-signal, `flowsom`, `leiden`,
`ev_subtype`, `tissue_of_origin`. Per-protein column in `var`:
`misev_category`. `refresh_ev_metrics` recomputes the derived `obs`
columns after a manual subset.

## MISEV2023 panel (from `misev_markers()`)

Five categories: `transmembrane` (CD9/CD63/CD81/CD82/CD37 …),
`cytosolic` (TSG101/PDCD6IP/SDCBP/CHMP4A/CHMP4B …), `contaminant`
(APOA1/APOA2/APOB/APOC3/APOE …), `organelle`
(CANX/HSPA5/GOLGA2/CYCS/TOMM20 …), `functional`
(EPCAM/ERBB2/EGFR/MET/MUC1 …).

## Generic vs EV-domain split

`scale`, `pca`, `neighbors`, `leiden`, `umap` (under `ov.pp`) and
`embedding`, `dotplot`, `marker_heatmap`, `cellproportion`,
`group_heatmap` (under `ov.pl`) are **omicverse-native** and consume
the EV `AnnData` directly. Only the EV-specific steps are in
`ov.single.ev`. The tutorial alternates between the two namespaces
explicitly — generic numerics never get an EV-namespace copy.

## Tutorial-grounded behaviour

`t_single_ev.ipynb` runs on the real `ov.datasets.ev_pba()` dataset
and reproduces the PBA paper (Wu et al. 2019) Fig. 4a (source ×
protein pseudobulk heatmap), Fig. 4b (1 / 2 / ≥3-protein t-SNE
strata) and Fig. 5a (source-selective DEPC bar chart). The
≥3-protein stratification is the documented fix for the sparsity
"firework" embedding artifact. Protein `var_names` carry antibody
barcode suffixes (`CD9_A`, `CD63_C`, `CD9_B`); `classify_markers` and
`annotate_ev_subtype` resolve them internally.

## Compatibility notes

- `ov.single.ev` ships in omicverse 2.2.1rc1+ (merged via the
  single-EV module PR). On older installs the namespace is absent —
  check `hasattr(ov.single, 'ev')` and advise an upgrade.
- Functions with `inplace=False` (e.g. `qc`, `contaminant_score`,
  `detect_doublets`, `subtract_isotype`) **return a new AnnData by
  default** — assign the result back (`adata = ov.single.ev.qc(...)`).
  `normalize`, `classify_markers`, `annotate_ev_subtype`, `flowsom`
  mutate in place.
- For a generic table via `read_ev_matrix`, `value_type` cannot be
  inferred — it must be passed.
