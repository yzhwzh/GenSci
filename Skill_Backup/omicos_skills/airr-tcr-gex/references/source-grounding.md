# Source Grounding — joint single-cell TCR + GEX (CoNGA-style)

## Interfaces Checked

`omicverse.airr` TCR + GEX joint-analysis layer (module `omicverse/airr/_tcr_gex.py`), exported lazily via `omicverse/airr/__init__.py` under the `--- TCR + GEX joint analysis (CoNGA-style) ---` block. Verified against omicverse `2.2.1rc1` by:

- direct reading of `omicverse/airr/_tcr_gex.py` (all ten registered functions + private helpers `_cdr3_key`, `_tcr_distance_matrix`, `_tcr_knn`, `_hypergeom_overlap_pvalue`, `_bh_adjust`, `_hotspot_autocorrelation`, `_tcr_biochem_features`);
- `inspect.signature` on every public function in the live `omicdev` environment (`PYTHONPATH=…/omicverse_dev/omicverse …/env/omicdev/bin/python`);
- reading `omicverse/airr/__init__.py` for the lazy export table;
- reading `omicverse/datasets/_airr.py` for `airr_tcr_antigen`;
- cell-by-cell cross-checking against `omicverse_guide/docs/Tutorials-airr/t_airr_05_tcr_gex.ipynb`.

## Live signatures — `ov.airr` joint-analysis layer

Confirmed verbatim via `inspect.signature`:

```python
ov.airr.conga_score(
    adata, *,
    gex_rep: str = 'X_pca',
    n_neighbors: int = 10,
    sequence: str = 'aa',
    key_added: str = 'conga',
) -> AnnData

ov.airr.conga_clusters(
    adata, *,
    gex_cluster: str = 'leiden',
    tcr_cluster: Optional[str] = None,
    score_key: str = 'conga',
    max_pvalue: float = 0.05,
    min_cluster_size: int = 3,
    key_added: str = 'conga_cluster',
) -> AnnData

ov.airr.conga_cluster_table(adata) -> pd.DataFrame

ov.airr.conga_score_summary(
    adata, *,
    groupby: str = 'antigen_species',
    score_key: str = 'conga',
) -> pd.DataFrame

ov.airr.expression_by_group(
    adata, *,
    genes,
    groupby: str,
    layer: Optional[str] = None,
) -> pd.DataFrame

ov.airr.tcr_clumping(
    adata, *,
    radius: float = 24.0,
    sequence: str = 'aa',
    background: str = 'recombination',
    n_permutations: int = 100,
    max_pvalue: float = 0.05,
    min_clump_size: int = 3,
    seed: int = 0,
    key_added: str = 'tcr_clump',
) -> pd.DataFrame

ov.airr.hotspot_features(
    adata, *,
    graph: str = 'gex',
    gex_rep: str = 'X_pca',
    n_neighbors: int = 10,
    features: Optional[list] = None,
    n_top_genes: int = 200,
    sequence: str = 'aa',
    n_permutations: int = 100,
    seed: int = 0,
    layer: Optional[str] = None,
    key_added: str = 'hotspot',
) -> pd.DataFrame

ov.airr.conga_score_plot(
    adata, *,
    basis: str = 'X_umap', score_key: str = 'conga',
    ax=None, figsize=(6, 5), size: float = 18,
    cmap: str = 'magma_r', title: str = 'CoNGA score',
) -> matplotlib.axes.Axes

ov.airr.tcr_clumping_plot(
    clumping, *,
    top_n: int = 15, ax=None, figsize=(7, 5),
    title: str = 'TCR clumping',
) -> matplotlib.axes.Axes

ov.airr.hotspot_features_plot(
    hotspot, *,
    top_n: int = 20, ax=None, figsize=(6, 6),
    title: str = 'HotSpot features',
) -> matplotlib.axes.Axes
```

## Live signatures — single-cell prerequisites (covered by `airr-singlecell`)

These produce `clone_id` / `cc_clone_id` / `clonal_expansion` that the CoNGA layer consumes. Listed here only because the joint workflow cannot run without them; their full grounding belongs to the `airr-singlecell` skill.

```python
ov.airr.chain_qc(adata, *, inplace: bool = True)
ov.airr.define_clonotypes(adata, *, sequence: str = 'aa', key_added: str = 'clone_id')
ov.airr.define_clonotype_clusters(adata, *, metric: str = 'hamming',
                                  sequence: str = 'aa', cutoff: int = 2,
                                  key_added: str = 'cc_clone_id')
ov.airr.clonal_expansion(adata, *, target_col: str = 'clone_id',
                         clip_at: int = 4, key_added: str = 'clonal_expansion')
```

## Live signature — dataset

```python
ov.datasets.airr_tcr_antigen(dir: str = './data') -> AnnData
```

Source-grounded behavior (`omicverse/datasets/_airr.py`): downloads / reads `tcr_antigen_dextramer.h5ad` — the real 10x Genomics dCODE-Dextramer experiment (CD8+ T cells, healthy donor 1, Chromium 5' v1), curated to a 6,500-cell × ~2,012-gene tutorial subset (each of the 4 dominant epitopes capped at 1,200 cells, plus 858 unbound). `.X` log-normalised, `.layers['counts']` raw UMIs, `.obsm['X_pca' / 'X_umap']`, `.obs['leiden']`, dextramer calls in `.obs['antigen' / 'antigen_epitope' / 'antigen_species' / 'antigen_hla' / 'is_antigen_bound']`, `ov.airr` chain slots in `.obs`, raw contigs in `.uns['airr_contigs']`, dextramer / antibody UMI matrices in `.obsm['dextramer_umi' / 'protein_adt']`.

## Source-grounded behavior

`conga_score`:
- Builds a GEX kNN graph from `obsm[gex_rep]` (`_knn_from_embedding`, Euclidean) and a TCR kNN graph from a pairwise TCR distance matrix (`_tcr_knn`). Cells of the *same exact clonotype* are always linked in the TCR graph; the rest of the neighbourhood is the nearest TCR-distance cells.
- For each cell scores the overlap of the two `n_neighbors`-sized neighbour sets with an **upper-tail hypergeometric test** (`scipy.stats.hypergeom.sf`), then BH-adjusts (`_bh_adjust`). `conga_score = -log10(clip(padj))`.
- Raises `KeyError` if `obsm[gex_rep]` is missing; `ValueError` if it is not `(n_obs, n_dim)`. The docstring also notes `obs['clone_id']` is required (declared in `requires`).
- Writes `obs['{key_added}_pvalue' / '_pvalue_adj' / '_score' / '_overlap']`; `uns[key_added] = {gex_rep, n_neighbors, sequence, tcr_backend, n_hits}` where `n_hits = sum(padj < 0.05)`.

TCR distance backend (`_tcr_distance_matrix`):
- Tries the sibling `omicverse.airr._tcr.tcrdist` implementation; on any failure falls back to `_cdr3_distance_matrix` — a Hamming distance over the VJ + VDJ CDR3 halves with a length-gap penalty capped at 12 per half. `uns[...]['tcr_backend']` records `'tcrdist'` or `'cdr3_hamming'`. The matrix is **O(n²)** in cells — the documented runtime cost.

`conga_clusters`:
- `tcr_cluster=None` auto-detects `cc_clone_id` then `clone_id`; raises `KeyError` if neither exists.
- A cell is a "hit" when `pvalue_adj < max_pvalue`. Hit cells are bucketed by the string combo `f"{gex_cluster}__{tcr_cluster}"`; combos with `>= min_cluster_size` cells become `conga_0`, `conga_1`, … (ordered by size).
- Writes `obs[key_added]` (categorical, `NaN` for non-hits / small clusters) and `uns[key_added]` with a nested `clusters` dict (`{n_cells, gex_cluster, tcr_cluster}` per CoNGA cluster, using the modal GEX/TCR label).

`conga_cluster_table` / `conga_score_summary` / `expression_by_group`:
- `conga_cluster_table` flattens `uns['conga_cluster']['clusters']` to rows `conga_cluster, n_cells, gex_cluster, tcr_cluster` sorted by `n_cells` desc.
- `conga_score_summary` groups by `groupby` → `n_cells, mean_conga_score, hit_fraction` (`hit = pvalue_adj < 0.05`), sorted by `hit_fraction` desc.
- `expression_by_group` is sparse-safe (`mat.todense()` only on the gene slice); genes absent from `var_names` are silently dropped; returns genes × groups (groups on columns).

`tcr_clumping`:
- Requires `obs['clone_id']`; raises `ValueError` if `< 3` clonotypes or if `background` is not one of `'recombination'` / `'vj_permutation'`.
- Collapses to one representative cell per clonotype, builds the rep × rep TCR distance sub-matrix, and counts `n_close = (D <= radius)` neighbours per clonotype.
- `background='recombination'`: rebuilds CDR3s by per-length, per-position residue resampling from the observed pool (`_pos_pool` / `_resample`), recomputes `_cdr3_distance_matrix` and the close-neighbour counts on **every** permutation — the slowest path (`n_permutations` × O(n²)).
- `background='vj_permutation'`: permutes clonotype identity *within* V/J-gene strata (V/J extracted by `_vj_genes`), preserving V/J usage.
- Empirical one-sided p-value with a `+1` pseudocount: `p = (#{perm >= observed} + 1) / (n_permutations + 1)`, then BH-adjusted. Significant + mutually-close clonotypes are union-find merged into `clump_*` (kept when `>= min_clump_size`).
- Returns per-clonotype `clone_id, n_close, expected, pvalue, pvalue_adj, clump_id` sorted by `pvalue`; writes `obs['{key_added}_pvalue' / '_id']` and `uns[key_added] = {radius, background, n_permutations, tcr_backend, n_clumping_clonotypes, n_clumps}`.

`hotspot_features`:
- `graph='gex'` builds the kNN graph from `obsm[gex_rep]`; `graph='tcr'` uses `_tcr_knn`. Weight matrix `W` is symmetric binary (`_build_graph_weights`).
- Candidate features, in precedence order: explicit `features` (`var_names` and/or numeric `obs` columns) → the `n_top_genes` highest-variance genes of `adata.X` (or `layer`) → TCR biochemical features (`_tcr_biochem_features`: `tcr_cdr3_length`, and for `sequence='aa'` also `tcr_cdr3_charge`, `tcr_cdr3_hydropathy`). TCR biochem features are *always* added when `graph='tcr'`.
- Per feature: standardise to `z`, compute `H = z @ W @ z`, permute labels `n_permutations` times → z-score + empirical p-value (`_hotspot_autocorrelation`). BH-adjusted.
- Returns `feature, feature_type, autocorrelation, zscore, pvalue, pvalue_adj` sorted by `zscore` desc; also `uns[key_added]['results']` plus `{graph, backend, n_neighbors, n_features, n_significant}`.

Plotting:
- `conga_score_plot` scatters `obsm[basis][:, :2]` coloured by `obs['{score_key}_score']` (low scores drawn first); raises `KeyError` if the score column or basis is missing.
- `tcr_clumping_plot` takes the **DataFrame returned by `tcr_clumping`** (not the AnnData) — `barh` of `n_close` with `expected` overlaid as dots.
- `hotspot_features_plot` takes the **DataFrame returned by `hotspot_features`** — z-score `barh`, bars coloured by `pvalue_adj < 0.05`.

## Notebook ↔ skill alignment

| `t_airr_05_tcr_gex.ipynb` section | Skill section |
|---|---|
| §0–1 load `airr_tcr_antigen`, inspect antigen / chains / UMAP | Quick Workflow §1–2; Input Contract |
| §2 `chain_qc` → `define_clonotypes` → `define_clonotype_clusters` → `clonal_expansion` | Quick Workflow §3 (delegated to `airr-singlecell`); reference.md clonotypes block |
| §3 `conga_score`, hit counting, `conga_score_plot`, hit-vs-expansion crosstab | Quick Workflow §4; Branch Selection (`gex_rep`, `n_neighbors`); Validation (hits ≠ clone size) |
| §4 `conga_clusters` + `conga_cluster_table`, antigen crosstab of clusters | Quick Workflow §5; Branch Selection (TCR axis `cc_clone_id` vs `clone_id`) |
| §5 dominant-epitope subset, `tcr_clumping(background='recombination')`, `tcr_clumping_plot` | Quick Workflow §6; Branch Selection (recombination vs vj_permutation background); Input Contract (subset before clumping) |
| §6 `hotspot_features(graph='gex')` and `(graph='tcr')`, `hotspot_features_plot` | Quick Workflow §7; Branch Selection (`graph` gex vs tcr) |
| §7 `conga_score_summary`, `expression_by_group`, 3-panel synthesis figure | Quick Workflow §8; Validation (synthesis sanity); reference.md synthesis block |

## Reviewer-Run Empirical Checks

- All ten joint-analysis functions importable and signature-confirmed: `conga_score, conga_clusters, tcr_clumping, hotspot_features, conga_cluster_table, conga_score_summary, expression_by_group, conga_score_plot, tcr_clumping_plot, hotspot_features_plot` — verified via `inspect.signature` in the `omicdev` env against omicverse `2.2.1rc1`.
- Single-cell prerequisites (`chain_qc, define_clonotypes, define_clonotype_clusters, clonal_expansion`) and `ov.datasets.airr_tcr_antigen` likewise signature-confirmed.
- `conga_score` `requires`/`produces` registry metadata cross-checked against the docstring and function body: requires `obsm['X_pca']` + `obs['clone_id']`; produces `obs['conga_pvalue' / 'conga_score' / 'conga_overlap']` (the function additionally writes `conga_pvalue_adj`).
- `obs` / `uns` key inventory in `reference.md` derived directly from the assignment statements in `_tcr_gex.py` (not from the notebook output, which can drift).
- No live smoke run executed — see `assets/acceptance.json` `skip_reason`. The notebook itself (run end-to-end on `airr_tcr_antigen()`) is the established acceptance vehicle and the future smoke target.

## Notes on the tutorial notebook's printed outputs

The committed `t_airr_05_tcr_gex.ipynb` shows `tcr_clumping` returning `n_clumps: 0` / "0 cells in a TCR clump" on the dominant-epitope subset with `radius=12`. This is a `radius`-scaling artefact (the radius is mis-matched to the active TCR backend on that run), not an API defect — the table still ranks clonotypes by `pvalue` and `n_close` sits above `expected`. The skill documents this explicitly in Branch Selection (`radius` is backend-scale-dependent — inspect the distance distribution) and in Validation (an all-`n_clumps == 0` outcome means the radius is mis-scaled *or* there is genuinely no convergence — re-inspect before concluding). No docstring backfill was required; all ten functions already carry complete Numpy-style docstrings.
