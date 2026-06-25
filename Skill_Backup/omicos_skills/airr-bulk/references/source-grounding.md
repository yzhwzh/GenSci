# Source Grounding — bulk AIRR-seq (TCR/BCR) repertoire analysis

## Interfaces Checked

`omicverse.airr` bulk surface (`pyimmunarch` backend). Verified by reading the
source — `omicverse/airr/__init__.py`, `omicverse/airr/_bulk.py`,
`omicverse/airr/_metrics.py`, `omicverse/airr/plotting.py` — and by live
`inspect.signature` on every cited symbol with the `omicdev` environment
(`PYTHONPATH=.../omicverse_dev/omicverse  .../env/omicdev/bin/python`).
Cell-by-cell cross-checking against `t_airr_02_bulk.ipynb`.

## Live signatures — bulk repertoire (`omicverse/airr/_bulk.py`)

Verified with `inspect.signature(ov.airr.<fn>)`:

```python
ov.airr.load_example_immdata(extdata_dir: Optional[str] = None)            # -> pyimmunarch.ImmunData
ov.airr.simulate_immdata(n_samples: int = 6, n_clones: int = 200,
                         receptor: str = 'TCR', seed: int = 0)             # -> ImmunData
ov.airr.cohort_groups(immdata, *, status_col: str = 'Status',
                      mapping: Optional[dict] = None) -> dict
ov.airr.repertoire_summary(immdata, *, meta=None)
ov.airr.spectratype_bulk(immdata, *, samples=None, groupby=None,
                         col: str = 'CDR3.aa', weight: str = 'Clones',
                         normalize: bool = True)
ov.airr.clonality(data, *, method: str = 'clonal.prop', **kwargs)
ov.airr.repertoire_diversity(data, *, method: str = 'chao1',
                             col: str = 'aa', **kwargs)
ov.airr.repertoire_overlap_bulk(data, *, method: str = 'public',
                                col: str = 'aa', **kwargs)
ov.airr.overlap_analysis(overlap, *, method: str = 'mds+hclust', k: int = 2)
ov.airr.public_clonotypes(data, *, col: str = 'aa+v',
                          quant: str = 'count', **kwargs)
ov.airr.public_repertoire(data, *, col: str = 'aa+v', quant: str = 'count',
                          coding_only: bool = True, min_samples: int = 1,
                          max_samples=None, filter_by: Optional[dict] = None,
                          meta=None, compare_to=None, apply_fun=None,
                          statistics: bool = False)
ov.airr.gene_usage_bulk(data, *, gene: str = 'hs.trbv',
                        norm: bool = False, **kwargs)
ov.airr.differential_gene_usage(gene_usage, *, groups, case: str,
                                control: str, name_col: str = 'Names')
ov.airr.gene_usage_analysis(gene_usage, *, distance: str = 'js',
                            reduction: str = 'mds', cluster: str = 'hclust',
                            k: int = 2, groups=None, cor: str = 'pearson',
                            base: float = 2.0, eps: float = 0.5,
                            min_samples: int = 2)
ov.airr.kmer_analysis(data, *, k: int = 3, col: str = 'aa',
                      coding_only: bool = True)
ov.airr.kmer_motif(kmers, *, method: str = 'freq', remove_stop: bool = True)
ov.airr.cdr3_aa_properties(data, *, sample: Optional[str] = None,
                           property=None, max_len: Optional[int] = None,
                           align: str = 'left')
ov.airr.cdr3_aa_properties_by_group(immdata, *, groups,
                                    property: str = 'hydropathy',
                                    max_len: int = 18, align: str = 'left')
ov.airr.annotate_antigen_bulk(data, *, db, db_path: Optional[str] = None,
                              data_col='CDR3.aa', db_col=None, species=None,
                              chain=None, pathology=None,
                              annotate: bool = True,
                              epitope_col='antigen_epitope',
                              antigen_col='antigen_gene',
                              species_col='antigen_species', **load_kwargs)
ov.airr.antigen_load_summary(annotated, *, sample_cols, groups=None,
                             by: str = 'Species') -> dict
ov.airr.track_clonotypes(data, *, which=(1, 15), col: str = 'aa',
                         norm: bool = True, **kwargs)
```

## Live signatures — helpers + plotting

```python
ov.airr.summarize_by_group(data, *, group, value=None,
                           agg=('mean', 'std'), pivot=False)              # _metrics.py
ov.airr.cluster_purity(labels, truth, *, ignore_label=-1)                 # _metrics.py
ov.airr.kmer_motif_plot(profile, *, ax=None, figsize=(8, 4),
                        cmap='tab20', title='K-mer motif')                # plotting.py
ov.airr.cdr3_aa_profile_plot(profile, *, ax=None, figsize=(8, 4),
                             cmap='tab20', title='CDR3 amino-acid profile')
ov.airr.gene_usage_analysis_plot(result, *, ax=None, figsize=(6, 5),
                                 size=80, cmap='tab10', label_points=True,
                                 title='Gene-usage analysis')
ov.airr.group_box_plot(table, *, value, group='group', order=None,
                       ax=None, figsize=(4.5, 3.5), title='', palette=None)
ov.datasets.vdjdb_reference(dir: str = './data') -> pd.DataFrame
```

## Backend mapping — `ov.airr` → `pyimmunarch`

Read directly from `_bulk.py`. Every bulk function is a thin wrapper; the
backend is lazy-imported via `_require_immunarch()` (raises an actionable
`ImportError` pointing at `pip install omicverse[airr]`).

| `ov.airr` function | `pyimmunarch` call |
|---|---|
| `repertoire_diversity` | `repDiversity(data, method, col, **kwargs)` |
| `clonality` | `repClonality(data, method, **kwargs)` |
| `repertoire_overlap_bulk` | `repOverlap(data, method, col, **kwargs)` |
| `overlap_analysis` | `repOverlapAnalysis(overlap, method, k)` |
| `gene_usage_bulk` | `geneUsage(data, gene, norm, **kwargs)` |
| `gene_usage_analysis` | `geneUsageAnalysis(...)` + sklearn MDS/TSNE + scipy hclust/kruskal |
| `public_clonotypes` | `pubRep(data, col, quant, **kwargs)` |
| `public_repertoire` | `pubRep` + `pubRepFilter` + `pubRepApply` + `pubRepStatistics` |
| `track_clonotypes` | `trackClonotypes(data, which, col, norm, **kwargs)` |
| `kmer_analysis` | `getKmers(data, k, col, coding_only)` |
| `kmer_motif` | `kmer_profile(data, method, remove_stop)` |
| `cdr3_aa_properties` | `cdr3_aa_profile(rep, property, max_len, align)` (`AA_PROPERTIES`) |
| `annotate_antigen_bulk` | `dbLoad` (+ format string) and `dbAnnotate(data, db, data_col, db_col)` |
| `load_example_immdata` | `pyimmunarch.load_example_immdata(...)` (count-column repair) |

Source-grounded behavior notes:
- `repertoire_diversity` `method` accepts `'chao1'`, `'hill'`, `'div'`,
  `'gini.simp'`, `'inv.simp'`, `'gini'`, `'dxx'`, `'d50'`, `'raref'` (docstring +
  `register_function` description). `col` is the clonotype-defining column
  (`'aa'` / `'nt'` / `'aa+v'`).
- `clonality` `method` ∈ `{'clonal.prop', 'homeo', 'top', 'rare'}`.
- `repertoire_overlap_bulk` `method` ∈ `{'public', 'overlap', 'jaccard',
  'tversky', 'cosine', 'morisita'}`; returns a symmetric sample × sample frame.
- `gene_usage_analysis` is a *composite*: `geneUsageAnalysis` for the
  distance/divergence matrix, then `sklearn.manifold.MDS`/`TSNE` (or
  `geneUsageAnalysis(method='pca')`) for the 2-D embedding, then
  `scipy.cluster.hierarchy` / `sklearn.cluster` for clustering, then
  `scipy.stats.kruskal` per gene when `groups` is supplied. Returns a dict with
  `'distance'`, `'embedding'`, `'clusters'` (omitted if `cluster=None`) and
  `'kruskal'` (only when `groups` given).
- `kmer_motif` collapses a multi-sample `kmer_analysis` table (`Kmer` + per-sample
  columns) to a single `Kmer`/`Count` table before calling `kmer_profile`
  (occurrences summed across samples) — verified in the `_bulk.py` body.
- `cdr3_aa_properties` with a **list** `property=` profiles each property and
  concatenates them (rows named after the properties); with a scalar it returns
  the single backend `cdr3_aa_profile` frame.
- `annotate_antigen_bulk` with `annotate=True` (default) collapses the DB to one
  `Epitope`/`Antigen`/`Species` label per match key, merges it back, adds a
  per-clonotype `total_clones`, and sets `.attrs['n_query']`,
  `.attrs['n_matched']`, `.attrs['hit_rate']`. `annotate=False` returns the bare
  `dbAnnotate` table.
- `load_example_immdata` repairs all-NA `Clones`/`Proportion` columns (assigns a
  unit count, recomputes the proportion) so count-dependent analyses run cleanly.
- `cohort_groups` / `repertoire_summary` / `spectratype_bulk` /
  `differential_gene_usage` / `cdr3_aa_properties_by_group` /
  `antigen_load_summary` / `summarize_by_group` are pure-pandas omicverse-side
  helpers (no backend call) — confirmed by reading their bodies.

## Datasets

- `ov.airr.load_example_immdata()` — bundled `pyimmunarch` example: a 12-sample
  TCR-beta cohort (6 MS + 6 healthy controls). `.meta` carries `Status` (`MS` /
  `C`), `Sex`, `Age`, `Lane`.
- `ov.airr.simulate_immdata(...)` — synthetic `ImmunData` (power-law clone sizes,
  shared + private clonotypes, two-level `group`); no download.
- `ov.datasets.vdjdb_reference(dir='./data')` — the real VDJdb (~132k human
  TCR-epitope records; `gene`, `cdr3_aa`, `v_call`, `antigen_epitope`,
  `antigen_gene`, `antigen_species`, `vdjdb_score`, …). Pre-filter to the cohort
  chain (`vdjdb[vdjdb['gene']=='TRB']`) before `annotate_antigen_bulk`.

## Notebook ↔ skill alignment

| `t_airr_02_bulk.ipynb` section | Skill section |
|---|---|
| §1 load cohort + `cohort_groups` | Quick Workflow §1-2; Minimal Execution Patterns (cell 0) |
| §2 `repertoire_summary` + `spectratype_bulk` | Quick Workflow §3; Patterns cell 1 |
| §3 `clonality` (`top` / `homeo`) | Quick Workflow §4; Branch Selection (`clonality` method) |
| §4 `repertoire_diversity` (`chao1` / `d50` / `hill` / `raref`) | Quick Workflow §5; Branch Selection (diversity estimator); Patterns cell 3 |
| §5 `repertoire_overlap_bulk` + `public_clonotypes` | Quick Workflow §6; Branch Selection (overlap metric); Patterns cell 4 |
| §6 `gene_usage_bulk` + `differential_gene_usage` | Quick Workflow §7; Patterns cell 5 |
| §7 `track_clonotypes` | Quick Workflow §10; Patterns cell 8 |
| §8 `kmer_analysis` + `kmer_motif` + `kmer_motif_plot` | Quick Workflow §8; Branch Selection (`kmer_motif` method); Patterns cell 6 |
| §9 `cdr3_aa_properties` / `cdr3_aa_properties_by_group` / `cdr3_aa_profile_plot` | Quick Workflow §8; Patterns cell 6 |
| §10 `gene_usage_analysis` + `gene_usage_analysis_plot` | Quick Workflow §7; Branch Selection (gene-usage depth); Patterns cell 5 |
| §11 `overlap_analysis` + `cluster_purity` | Quick Workflow §6; Patterns cell 4; reference.md cross-group helper |
| §12 `public_repertoire` (filter / statistics / compare) | Quick Workflow §6; Patterns cell 9 |
| §13 `annotate_antigen_bulk` + `vdjdb_reference` + `antigen_load_summary` | Quick Workflow §9; Branch Selection (`annotate`, DB choice); Patterns cell 7 |
| §14 synthesis (cross-group comparison table) | Quick Workflow §11; Validation (cross-group caveat) |

## Reviewer-Run Empirical Checks

- All cited bulk functions importable / lazy-resolvable:
  `for fn in [...]: getattr(ov.airr, fn)` — every name in `_LAZY_ATTRS` of
  `omicverse/airr/__init__.py` resolves; the bulk set maps to `._bulk`, the
  helpers to `._metrics`, the plots to `.plotting`. ✓
- `inspect.signature` run live on all 22 bulk functions + 4 plotting helpers +
  `cluster_purity` + `ov.datasets.vdjdb_reference` (omicdev env) — every
  signature in this document is the live signature. ✓
- `gene_usage_analysis` / `overlap_analysis` / `public_repertoire` /
  `antigen_load_summary` / `cohort_groups` return dicts; the result keys
  (`embedding`/`coords`/`clusters`/`kruskal`, `by_species`/`species_by_sample`/
  `by_group`, `meta`/`groups`/`sample_to_group`) verified by reading the
  function bodies in `_bulk.py`.
- No live smoke run executed — the bundled `pyimmunarch` 12-sample TCR-beta
  cohort (`load_example_immdata`) is the established acceptance vehicle for
  `t_airr_02_bulk.ipynb` and would serve as the future smoke target; running it
  requires the optional `omicverse[airr]` (`pyimmunarch`) backend.
