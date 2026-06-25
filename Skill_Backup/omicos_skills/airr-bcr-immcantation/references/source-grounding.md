# Source Grounding — BCR / IgH repertoire (Immcantation)

## Interfaces Checked

`omicverse.airr` B-cell surface (`omicverse/airr/_bcr.py`, registered via
`omicverse/airr/__init__.py`'s `_LAZY_ATTRS`) and the five Immcantation-parity
backend packages it dispatches to. Verified via `inspect.signature` on the
live `ov.airr.*` functions **and** on the underlying backend functions, plus a
direct full read of `omicverse/airr/_bcr.py` and a cell-by-cell cross-check
against `omicverse_guide/docs/Tutorials-airr/t_airr_03_bcr.ipynb`.

Environment: `omicverse 2.2.1rc1`, Python 3.10 (`/scratch/users/steorra/env/omicdev`).
All five backends import cleanly: `pyalakazam`, `pyshazam`, `pyscoper`,
`pytigger`, `pydowser` (installed by `pip install omicverse[airr]`).

## Live signatures — `ov.airr` B-cell functions

```python
ov.datasets.airr_bcr(dir: str = './data') -> pd.DataFrame

ov.airr.distance_threshold(db, *, model='ham', threshold_method='density',
                           **kwargs) -> (threshold, db_with_dist)

ov.airr.clonal_clustering(db, *, method='hierarchical', threshold=None,
                          **kwargs) -> pd.DataFrame

ov.airr.reconstruct_germlines(db, *, references, locus='locus',
                              seq='sequence_alignment', v_call='v_call',
                              d_call='d_call', j_call='j_call',
                              clone='clone_id', fields=None,
                              trim_lengths=False, na_rm=True, **kwargs) -> pd.DataFrame

ov.airr.collapse_germlines(db, *, clone='clone_id',
                           cols=('germline_alignment',
                                 'germline_alignment_d_mask')) -> pd.DataFrame

ov.airr.mutation_analysis(db, *, frequency=False, combine=False,
                          region='v', **kwargs) -> pd.DataFrame

ov.airr.mutation_by_region(mut_reg, *, regions=None, subset=None) -> pd.Series

ov.airr.shm_targeting(db, **kwargs) -> pyshazam.TargetingModel

ov.airr.baseline_selection(db, *, group_by=None, test_statistic='focused',
                           region='v', collapse=True, clone='clone_id',
                           **kwargs) -> pd.DataFrame

ov.airr.clonal_abundance(db, *, clone='clone_id', group=None, copy=None,
                         min_n=30, max_n=None, uniform=True, ci=0.95,
                         nboot=200, seed=None, as_curve_data=False, **kwargs)

ov.airr.hill_diversity(db, *, min_q=0, max_q=4, step_q=0.1, **kwargs) -> DiversityCurve

ov.airr.bcr_gene_usage(db, *, gene='v_call', mode='gene', groups=None,
                       clone=None, copy=None, fill=False, first=True,
                       remove_na=True, pivot=False, values='seq_freq',
                       **kwargs) -> pd.DataFrame

ov.airr.aa_properties(db, *, seq='junction', nt=True, **kwargs) -> pd.DataFrame

ov.airr.lineage_trees(db, *, build='pratchet', trait=None,
                      format_kwargs=None, **kwargs) -> pd.DataFrame

ov.airr.lineage_tests(clones, *, method='correlation', **kwargs)

ov.airr.find_novel_alleles(db, germline_db, **kwargs) -> pd.DataFrame

ov.airr.infer_genotype(db, *, germline_db=None, novel=None,
                       method='frequency', **kwargs) -> pd.DataFrame

ov.airr.isotype_class(data, *, col='c_call', mapping=None) -> pd.Series

ov.airr.isotype_composition(clones, *, group='sample_id', isotype='c_call',
                            normalize=True) -> pd.DataFrame

ov.airr.clone_timepoint_distribution(clones, *, clone='clone_id',
                                     group='sample_id', min_size=8) -> pd.DataFrame

ov.airr.normalize_gene_calls(db, *, cols=('v_call','j_call'),
                             strip_prefix=True, drop_allele_status=True,
                             first_only=True) -> pd.DataFrame

ov.airr.clonal_abundance_plot(abundance, *, ax=None, figsize=(6, 4),
                              cmap='tab10', ci_alpha=0.2,
                              title='Rank abundance')
```

All signatures confirmed by `inspect.signature` against the importable
`ov.airr.*` objects.

## Backend dispatch map — verified

`_bcr.py` is a thin `method=`-style dispatch layer; each `ov.airr` function
calls a concrete backend function (signatures below verified by
`inspect.signature` on the backend modules):

| `ov.airr` function | backend call(s) |
|---|---|
| `distance_threshold` | `pyshazam.distToNearest(db, model=…)` → `pyshazam.findThreshold(dists, method=…)` |
| `clonal_clustering` (`identical`) | `pyscoper.identicalClones(db, **kw)` |
| `clonal_clustering` (`hierarchical`) | `pyscoper.hierarchicalClones(db, threshold, **kw)` |
| `clonal_clustering` (`spectral`) | `pyscoper.spectralClones(db, **kw)` |
| `reconstruct_germlines` | `pydowser.createGermlines(db, references, …)` |
| `mutation_analysis` | `pyshazam.observedMutations(db, frequency=…, combine=…, regionDefinition=…)` |
| `shm_targeting` | `pyshazam.createTargetingModel(db, **kw)` |
| `baseline_selection` | `pyshazam.collapseClones` → `calcBaseline` → `groupBaseline` → `summarizeBaseline` |
| `clonal_abundance` | `pyalakazam.estimateAbundance(db, clone=…, group=…, nboot=…)` |
| `hill_diversity` | `pyalakazam.alphaDiversity(db, min_q=…, max_q=…, step_q=…)` |
| `bcr_gene_usage` | `pyalakazam.countGenes(db, gene=…, mode=…, groups=…)` (+ optional `.pivot`) |
| `aa_properties` | `pyalakazam.aminoAcidProperties(db, seq=…, nt=…)` |
| `lineage_trees` | `pydowser.formatClones(db, **fmt)` → `pydowser.getTrees(clones, build=…, trait=…)` |
| `lineage_tests` (`switches`) | `pydowser.findSwitches(clones, trait=…, permutations=…)` |
| `lineage_tests` (`correlation`) | `pydowser.correlationTest(clones, **kw)` |
| `find_novel_alleles` | `pytigger.find_novel_alleles(db, germline_db, **kw)` |
| `infer_genotype` (`frequency`) | `pytigger.infer_genotype(db, germline_db=…, novel=…)` |
| `infer_genotype` (`bayesian`) | `pytigger.infer_genotype_bayesian(db, germline_db=…, novel=…)` |
| `isotype_class` / `isotype_composition` / `clone_timepoint_distribution` / `mutation_by_region` / `collapse_germlines` / `normalize_gene_calls` | pure pandas — no backend |

Verified backend signatures (subset):
```
pyscoper.hierarchicalClones(db, threshold, method='nt', linkage='single',
    normalize='len', junction='junction', v_call='v_call', j_call='j_call',
    clone='clone_id', locus='locus', first=False, ...)
pyshazam.distToNearest(db, sequenceColumn='junction', vCallColumn='v_call',
    jCallColumn='j_call', model='ham', normalize='len', first=True, ...)
pyshazam.observedMutations(db, sequenceColumn='sequence_alignment',
    germlineColumn='germline_alignment_d_mask', regionDefinition=None,
    frequency=False, combine=False, ...)
pyshazam.createTargetingModel(db, model='s', minNumMutations=50,
    minNumSeqMutations=500, ...)
pyshazam.calcBaseline(db, sequenceColumn='clonal_sequence',
    germlineColumn='clonal_germline', testStatistic='local',
    regionDefinition=None, targetingModel=None, ...)
pydowser.createGermlines(data, references, locus='locus',
    seq='sequence_alignment', v_call='v_call', d_call='d_call',
    j_call='j_call', clone='clone_id', na_rm=True, ...)
pydowser.readIMGT(directory, quiet=False) -> Dict[str, Dict[str, Dict[str, str]]]
pydowser.formatClones(data, seq='sequence_alignment', clone='clone_id',
    germ='germline_alignment_d_mask', ...)
pydowser.getTrees(clones, build='pratchet', trait=None, ...)
pytigger.infer_genotype(data, germline_db=None, novel=None, v_call='v_call',
    seq='sequence_alignment', fraction_to_explain=0.875, ...)
pytigger.find_novel_alleles(data, germline_db, v_call='v_call',
    germline_min=200, min_seqs=50, ...)
pyalakazam.estimateAbundance(data, clone='clone_id', copy=None, group=None,
    min_n=30, uniform=True, ci=0.95, nboot=200, seed=None)
pyalakazam.alphaDiversity(data, min_q=0, max_q=4, step_q=0.1, ci=0.95, **kw)
pyalakazam.countGenes(data, gene, groups=None, copy=None, clone=None,
    mode='gene', first=True, remove_na=True)
```

## Source-grounded behaviour notes

- **`distance_threshold`** returns `(threshold, db_with_dist)` — `threshold`
  may be `None` if `findThreshold` cannot locate a valley; the histogram of
  `db_dist['dist_nearest']` must be plotted and confirmed bimodal. `_bcr.py`
  reads `getattr(thr_obj, 'threshold', thr_obj)` so it tolerates both a scalar
  and a threshold object.
- **`clonal_clustering`** — `method='hierarchical'` raises `ValueError` if
  `threshold` is `None`; `method='spectral'` only forwards `threshold` when
  given (`kwargs.setdefault`). The `linkage` kwarg is forwarded straight to
  `pyscoper.hierarchicalClones` (default `'single'`; the tutorial passes
  `'complete'`).
- **`mutation_analysis`** — `region` maps to a `regionDefinition` constant on
  `pyshazam` (`IMGT_V_BY_REGIONS` / `IMGT_VDJ_BY_REGIONS`); `region` is
  ignored when `combine=True`. Region-split output columns are
  `mu_freq_<region>_r` / `mu_freq_<region>_s` (or `mu_count_*`).
- **`mutation_by_region`** consumes that region-split table and, per region,
  computes `(mu_freq_<r>_r + mu_freq_<r>_s).mean()`. Raises `KeyError` with an
  actionable message if the columns are absent (run `mutation_analysis(...,
  combine=False, region='v')` first).
- **`baseline_selection`** runs the four-step BASELINe pipeline; when
  `collapse=True` (default) it first builds per-clone consensus
  `clonal_sequence` / `clonal_germline` via `collapseClones`. It re-attaches
  the `group_by` label as a leading column (`summarizeBaseline` drops it). The
  output rows can duplicate per region/group — the tutorial calls
  `.drop_duplicates()`.
- **`shm_targeting`** — `minNumMutations` / `minNumSeqMutations` default to
  `50` / `500` on the backend; the tutorial lowers them to `20` / `200` for
  the shallow single-subject demo and explicitly flags the resulting motif
  ranking as noisy.
- **`reconstruct_germlines`** needs the nested IMGT mapping
  `{locus: {'V':…, 'D':…, 'J':…}}` from `pydowser.readIMGT('/path/to/IMGT')`
  plus the V/D/J germline-index columns. **The `pydowser` package bundles only
  a placeholder reference, not a complete IMGT V/D/J set** — production
  germline reconstruction requires a downloaded full IMGT reference. The
  `ov.datasets.airr_bcr()` table ships `germline_alignment` /
  `germline_alignment_d_mask` already populated, so the tutorial verifies the
  columns are present rather than rebuilding them, and SHM / BASELINe / lineage
  steps run directly. This is documented honestly in `SKILL.md` (Input Contract)
  and in the tutorial cell `57076e7e`.
- **`lineage_trees`** — `collapse_germlines` must run first so each clone has
  exactly one germline; `getTrees` returns a per-clone table with a `trees`
  column of phylo objects exposing `.n_tip` and `.edge_length`.
- **`infer_genotype` / `find_novel_alleles`** expect bare allele names —
  `normalize_gene_calls` strips the `Homsap … F` decorations the dataset
  carries. `germline_db` is a flat `{allele: sequence}` dict
  (`pytigger.load_sample_germline_ighv()` returns 344 IGHV alleles), distinct
  from the nested reference `reconstruct_germlines` takes.

## Notebook ↔ skill alignment

| Notebook section (`t_airr_03_bcr.ipynb`) | Skill section |
|---|---|
| `ov.datasets.airr_bcr()` + `productive == 'T'` filter + `isotype_class` | Quick Workflow §1-2; Input Contract |
| §2 `bcr_gene_usage` (V family / J gene / `pivot` by isotype) | Quick Workflow §3; reference.md gene-usage block |
| §3 `distance_threshold` (bimodal histogram) + `clonal_clustering` hierarchical `linkage='complete'` | Quick Workflow §5-6; Branch Selection (clustering method, threshold method) |
| §3 `clone_timepoint_distribution` | Interface Summary; reference.md |
| §4.1 `clonal_abundance` + `clonal_abundance_plot` | Quick Workflow §7 |
| §4.2 `hill_diversity` profile q=0/1/2 | Quick Workflow §7; Validation |
| §4.3 `reconstruct_germlines` (verified, placeholder-reference note) | Quick Workflow §4; Input Contract |
| §5 `mutation_analysis` (`combine=True`; `region='v'`) + `mutation_by_region` | Quick Workflow §8; Branch Selection (region scheme) |
| §5 `shm_targeting` (`minNumMutations=20`) | Quick Workflow §9; Branch Selection (targeting model) |
| §6 `baseline_selection` on expanded clones + `group_by='isotype_class'` | Quick Workflow §10; Branch Selection (test_statistic) |
| §7 `collapse_germlines` + `lineage_trees(build='pratchet')` | Quick Workflow §11; Branch Selection (parsimony vs ML) |
| §8 `normalize_gene_calls` + `infer_genotype` + `find_novel_alleles` | Quick Workflow §12; Branch Selection (frequency vs bayesian) |
| §8.5 `isotype_composition`, `aa_properties` | Interface Summary; reference.md |

## Reviewer-Run Empirical Checks

- All cited functions importable from the lazy surface:
  `for n in ['clonal_clustering','distance_threshold','mutation_analysis',
  'shm_targeting','baseline_selection','find_novel_alleles','infer_genotype',
  'lineage_trees','lineage_tests','hill_diversity','aa_properties',
  'reconstruct_germlines','clonal_abundance','bcr_gene_usage','isotype_class',
  'isotype_composition','clone_timepoint_distribution','mutation_by_region',
  'collapse_germlines','normalize_gene_calls','clonal_abundance_plot']:
  getattr(ov.airr, n)` ✓ (all resolve; signatures captured above).
- All five backends (`pyalakazam`, `pyshazam`, `pyscoper`, `pytigger`,
  `pydowser`) `import` cleanly in the `omicdev` environment ✓.
- `ov.datasets.airr_bcr` signature `(dir='./data') -> pd.DataFrame` ✓.
- No live end-to-end smoke run executed in this skill-writing pass — see
  `assets/acceptance.json` (`smoke_mode = "skipped"`). The Laserson 2014 IgH
  demo (`ov.datasets.airr_bcr()`) is the established acceptance vehicle for the
  tutorial and would serve as the future smoke target.

## Docstring state

Every B-cell function in `omicverse/airr/_bcr.py` already carries a complete
Numpy-style docstring (Parameters / Returns, ≥10 lines), including the
honest `reconstruct_germlines` note that it requires a complete IMGT
reference. No docstring backfill was required for this skill's source-grounding
pass — left as-is.
