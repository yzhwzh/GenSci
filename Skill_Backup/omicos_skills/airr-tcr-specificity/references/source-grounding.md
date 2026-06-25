# Source Grounding — TCR specificity analysis

## Interfaces Checked

`omicverse.airr` TCR-specificity layer — module `omicverse/airr/_tcr.py`
(verification helpers in `omicverse/airr/_metrics.py`), public surface declared
in `omicverse/airr/__init__.py` (`_LAZY_ATTRS`). Verified against omicverse
`2.2.1rc1` via `inspect.signature` + `inspect.getdoc` on the live `ov.airr`
objects (Python `/scratch/users/steorra/env/omicdev/bin/python`,
`PYTHONPATH` pointed at the dev checkout), and by direct reading of `_tcr.py`,
`_metrics.py` and `__init__.py`. Cross-checked cell-by-cell against the tutorial
notebook `omicverse_guide/docs/Tutorials-airr/t_airr_04_tcr.ipynb`.

## Live signatures — distance + embedding

```python
ov.airr.tcrdist(
    data, *, chain: str = 'beta',
    chains: Optional[Sequence[str]] = None,
    cdr3_weight: float = 3.0, gap_penalty: float = 4.0,
    ntrim: int = 3, ctrim: int = 2,
    include_vgene: bool = True,
) -> tuple[np.ndarray, pd.DataFrame]      # (D, df)

ov.airr.tcrdist_embedding(
    D, *, method: str = 'mds', n_components: int = 2,
    random_state: int = 0,
) -> np.ndarray
```

Source-grounded behavior:
- `tcrdist` returns `(D, df)` — `D` is the `(n, n)` distance matrix; `df` is the
  normalised clonotype frame with columns `cdr3_b_aa, v_b, j_b, cdr3_a_aa, v_a,
  j_a, count`. Row order of `df` matches `D` and is the *post-CDR3-clean* set,
  not the raw AnnData row set.
- Distance is a sum of BLOSUM62-derived per-residue substitution distances over
  CDR1/2/2.5/3; germline CDR1/2/2.5 contribution approximated by V-gene identity
  (`include_vgene=True`); CDR3 up-weighted by `cdr3_weight` (default 3.0).
- `tcrdist_embedding` symmetrises `(D + D.T) / 2`, then runs MDS (`method='mds'`)
  or t-SNE on the precomputed metric (`method='tsne'`).

## Live signatures — clustering

```python
ov.airr.tcr_neighbors(
    data, *, radius: float = 24.0, chain: str = 'beta',
    distance: Optional[np.ndarray] = None,
    df: Optional[pd.DataFrame] = None,
    min_cluster_size: int = 2, **tcrdist_kwargs,
) -> dict      # {'labels','n_neighbors','df','distance','radius'}

ov.airr.tcr_cluster(
    data, *, t: float = 36.0, criterion: str = 'distance',
    method: str = 'average', chain: str = 'beta',
    distance: Optional[np.ndarray] = None,
    df: Optional[pd.DataFrame] = None, **tcrdist_kwargs,
) -> dict      # {'labels','linkage','df','distance'}

ov.airr.giana_cluster(
    data, *, chain: str = 'beta', thr: float = 7.0,
    n_components: int = 16, n_pos: int = 8,
    require_same_v: bool = True, min_cluster_size: int = 2,
) -> dict      # {'labels','embedding','df'}

ov.airr.clustcr_cluster(
    data, *, chain: str = 'beta', n_neighbors: int = 8,
    n_pos: int = 8, resolution: float = 1.0,
    min_cluster_size: int = 2,
) -> dict      # {'labels','features','df'}
```

Source-grounded behavior:
- `tcr_neighbors` / `tcr_cluster` accept a precomputed distance matrix as `data`
  (or via `distance=`) provided `df=` is also supplied — this is how the tutorial
  reuses the `tcrdist` output instead of recomputing.
- `tcr_neighbors` `labels == -1` are singletons (components smaller than
  `min_cluster_size`); `tcr_cluster` `labels` are 0-based ids assigned to *every*
  TCR.
- `tcr_cluster` `linkage` is the SciPy linkage matrix `(n-1, 4)`.
- `giana_cluster` / `clustcr_cluster` are encoding-based (Atchley physicochemical
  features), near-linear-time, and take the AnnData / DataFrame directly — they
  never build a full distance matrix.

## Live signatures — GLIPH2 + meta-clonotypes

```python
ov.airr.specificity_groups(
    data, *, chain: str = 'beta', reference=None, **kwargs,
) -> dict

ov.airr.meta_clonotypes(
    data, *, chain: str = 'beta', background=None,
    radii: Sequence[float] = (0, 6, 12, 18, 24, 30, 36, 48),
    max_background_rate: float = 0.0001,
    min_neighbors: int = 2, add_motif: bool = True,
    **tcrdist_kwargs,
) -> pd.DataFrame
```

Source-grounded behavior:
- `specificity_groups` wraps the **`pygliph`** package (GLIPH2; shipped via
  `omicverse[airr]`). `_tcr.py` calls `_require("pygliph", ...)` and dispatches
  to `pygliph.gliph2(...)` or `pygliph.combined(...)` depending on which entry
  point the installed `pygliph` exposes (`refdb_beta` is the reference argument).
- `specificity_groups` returns a **dict** with keys (verified against the
  notebook output): `'motif_enrichment'`, `'global_enrichment'`, `'connections'`
  (TCR–TCR edge list), `'cluster_properties'` (the convergence-group table —
  columns include `type` = `local`/`global`, `tag` = motif, `cluster_size`,
  `fisher.score`, `OvE`, `total.score`), `'cluster_list'`, `'parameters'` (with
  `gliph_version`).
- `meta_clonotypes` returns a DataFrame, one row per centroid:
  `centroid_cdr3, v_gene, j_gene, radius, n_neighbors, background_rate` and
  (when `add_motif=True`) `motif` — a per-position IUPAC-style regex consensus.
- The `background` repertoire calibrates each radius: the radius is scanned
  largest-first from `radii` and shrunk until the background hit-rate falls at or
  below `max_background_rate`.

## Live signatures — logos / annotation / invariant cells

```python
ov.airr.cdr3_logo(
    data, *, chain: str = 'beta', kind: str = 'information',
    trim: int = 0, ax=None, title: Optional[str] = None,
) -> matplotlib.axes.Axes

ov.airr.cdr3_logo_background(
    data, background, *, chain: str = 'beta', trim: int = 0,
    pseudocount: float = 0.001, ax=None, title: Optional[str] = None,
) -> matplotlib.axes.Axes

ov.airr.annotate_antigen(
    data, reference: pd.DataFrame, *, chain: str = 'beta',
    match_v: bool = False, match_j: bool = False,
    max_distance: float = 0.0, gap_penalty: float = 4.0,
    key_added: Optional[str] = None, copy: bool = False,
) -> pd.DataFrame

ov.airr.detect_invariant(
    data, *, key_added: str = 'invariant_tcell', require_j: bool = True,
) -> AnnData | pd.DataFrame
```

Source-grounded behavior:
- `cdr3_logo` / `cdr3_logo_background` use the **`logomaker`** backend (lazy
  import). `cdr3_logo_background` letter heights are the log2 foreground/
  background frequency ratio.
- `annotate_antigen` matches each query CDR3 against the reference — exact when
  `max_distance == 0`, else within a TCRdist CDR3 radius. Reference column names
  are auto-detected (CDR3 `cdr3`/`junction_aa`/…, antigen/`epitope`, V/J genes,
  `species`/`Pathology`); the reference can be VDJdb, McPAS-TCR or IEDB. The
  function recognises `epitope` and `antigen` column names — the notebook renames
  VDJdb's `antigen_epitope`/`antigen_gene` to `epitope`/`antigen` for a clean
  match. Returns a per-query DataFrame with the best hit's annotation columns
  (`antigen`, `epitope`, `antigen_species`, …, `nan` where no hit).
- `detect_invariant` is a germline-gene rule on the alpha (`VJ`) chain: MAIT =
  `TRAV1-2` + `TRAJ33`/`TRAJ12`/`TRAJ20`; iNKT = `TRAV10`/`TRAV24` + `TRAJ18`.
  For AnnData input it returns the AnnData with `obs[key_added]` added (a
  categorical of `'MAIT'`/`'iNKT'`/`'conventional'`/`'unknown'`); for a
  DataFrame it adds an `invariant_tcell` column.

## Live signatures — helpers + validation

```python
ov.airr.clean_cdr3(value) -> str
ov.airr.usable_cdr3_mask(adata, *, chain: str = 'beta') -> pd.Series

ov.airr.cluster_purity(
    labels, truth, *, ignore_label=-1,
) -> tuple[pd.DataFrame, float]       # (tab, weighted_purity)

ov.airr.specificity_group_purity(
    groups, adata, *, truth_col: str = 'antigen_epitope',
    chain: str = 'beta', min_size: int = 2,
) -> pd.DataFrame

ov.airr.label_agreement(pred, truth) -> dict
ov.airr.benchmark_clustering(results, truth) -> pd.DataFrame
```

Source-grounded behavior:
- `usable_cdr3_mask` returns a boolean Series indexed by `adata.obs_names`,
  `True` where the cell has a usable CDR3 under the same `clean_cdr3` rule
  `ov.airr` applies internally. Used to align the ground-truth vector to the
  post-clean TCR set before any purity comparison.
- `cluster_purity` returns `(tab, weighted_purity)` — `tab` has one row per
  cluster (`cluster, size, top_epitope, purity`), `weighted_purity` is the
  size-weighted mean. `ignore_label=-1` excludes singletons.
- `specificity_group_purity` consumes the `specificity_groups` dict directly and
  maps each member CDR3 back to its dominant truth label; returns
  `tag, n_cdr3, top_epitope, purity` sorted by `n_cdr3` descending.
- `label_agreement` returns `{'n_total','n_compared','n_agree','agreement'}` —
  `n_compared` excludes missing predictions; `agreement` is `nan` when nothing
  is comparable.
- `benchmark_clustering` takes a `{method_name: labels}` dict and returns one row
  per method: `method, n_clusters, n_clustered, weighted_purity`.

## Datasets

```python
ov.datasets.airr_tcr_antigen(dir: str = './data') -> AnnData
ov.datasets.vdjdb_reference(dir: str = './data') -> pd.DataFrame
```

- `airr_tcr_antigen` — the 10x Genomics dCODE-Dextramer CD8+ T-cell dataset:
  6,500 cells × 2,012 genes, paired alpha/beta TCR in `obs` (`VDJ_1_*` = beta,
  `VJ_1_*` = alpha), dextramer-derived antigen ground truth in
  `obs['antigen'/'antigen_hla'/'antigen_epitope'/'antigen_species'/'is_antigen_bound']`.
  Verified loaded shape `6500 × 2012`; antigen species are EBV / CMV / Influenza
  / unbound / Cancer / HIV / … with four dominant epitopes (`GILGFVFTL`,
  `AVFDRKSDAK`, `KLGGALQAK`, `IVTDFSVIK`).
- `vdjdb_reference` — human VDJdb table, ~132,204 records, columns `gene,
  cdr3_aa, v_call, j_call, antigen_epitope, antigen_gene, antigen_species, mhc,
  mhc_class, vdjdb_score`.

## Backend notes

- **GLIPH2** (`specificity_groups`) requires the optional `pygliph` package —
  installed via `pip install omicverse[airr]`. `_tcr.py` raises a clear
  `ImportError` (via `_require`) when it is missing.
- **`logomaker`** is needed for `cdr3_logo` / `cdr3_logo_background`; imported
  lazily.
- Everything else in the TCR-specificity layer (TCRdist, all four clusterers,
  meta-clonotypes, `annotate_antigen`, `detect_invariant`, the validation
  helpers) is pure-numpy / scipy / scikit-learn — no extra dependency.

## Notebook ↔ skill alignment

| Notebook section | Skill section |
|---|---|
| §0–1 setup, `airr_tcr_antigen`, antigen-composition inspection | Quick Workflow §1; Input Contract |
| §1 `usable_cdr3_mask` + aligned truth vector | Quick Workflow §2; Input Contract (CDR3 alignment caveat) |
| §2 `tcrdist` + same-epitope distance histogram + `tcrdist_embedding` | Quick Workflow §3-4; Validation (distance diagnostic) |
| §3 `tcr_neighbors` / `tcr_cluster` + `cluster_purity` | Quick Workflow §5; Branch Selection (distance methods) |
| §4 `giana_cluster` / `clustcr_cluster` + `benchmark_clustering` | Quick Workflow §5; Branch Selection (which clusterer) |
| §5 `specificity_groups` (GLIPH2) + `specificity_group_purity` | Quick Workflow §6,11; Branch Selection (GLIPH2 vs distance) |
| §6 `meta_clonotypes` foreground vs unbound background | Quick Workflow §7; Branch Selection (meta-clonotypes) |
| §7 `cdr3_logo` / `cdr3_logo_background` | Quick Workflow §8 |
| §8 `annotate_antigen` (VDJdb, exact + `match_v`) + `label_agreement` | Quick Workflow §9,11; Branch Selection (annotation) |
| §9 `detect_invariant` (MAIT/iNKT) | Quick Workflow §10; Validation (invariant cells) |
| §10 synthesis recipe + method comparison table | reference.md (recommended workflow); Branch Selection |

## Reviewer-Run Empirical Checks

- All cited functions importable and signature-verified via `inspect.signature`
  on the live `ov.airr` objects: `tcrdist, tcr_neighbors, tcr_cluster,
  giana_cluster, clustcr_cluster, meta_clonotypes, specificity_groups,
  annotate_antigen, cdr3_logo, cdr3_logo_background, detect_invariant,
  clean_cdr3, usable_cdr3_mask, tcrdist_embedding, specificity_group_purity,
  cluster_purity, label_agreement, benchmark_clustering` ✓
- `ov.datasets.airr_tcr_antigen` and `ov.datasets.vdjdb_reference` exist and
  signatures verified ✓
- Return-dict key lists for `tcr_neighbors`, `tcr_cluster`, `giana_cluster`,
  `clustcr_cluster` and `specificity_groups` confirmed from `inspect.getdoc`
  Returns blocks and cross-checked against the notebook's printed output
  (`groups.keys()` → `['motif_enrichment','global_enrichment','connections',
  'cluster_properties','cluster_list','parameters']`) ✓
- No live smoke run executed in this skill's writing pass — the `airr_tcr_antigen`
  dextramer dataset (with built-in antigen ground truth) is the established
  acceptance vehicle for the tutorial and would serve as the future smoke target;
  it requires a network download plus the optional `pygliph` backend for the
  GLIPH2 step, so it is deferred (see `acceptance.json`).
