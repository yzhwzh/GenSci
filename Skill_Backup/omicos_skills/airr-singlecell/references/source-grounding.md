# Source Grounding — single-cell AIRR (TCR/BCR)

## Interfaces Checked

`omicverse.airr` — the single-cell side of the AIRR-seq suite (`ov.airr` v0.1.0,
`omicverse` 2.2.1rc1). Verified by direct reading of
`omicverse/airr/{__init__,io,_qc,_clonotype,_metrics,plotting,_tcr}.py` and by
live `inspect.signature` against the installed package. Cell-by-cell
cross-checking against the canonical tutorial
`omicverse_guide/docs/Tutorials-airr/t_airr_01_singlecell.ipynb`.

The `ov.airr` public surface is a lazy registry (`__init__._LAZY_ATTRS`); every
single-cell name this skill cites is an entry there, dispatched to the modules
below.

## Verification command

```
PYTHONPATH=/scratch/users/steorra/analysis/omicverse_dev/omicverse \
  /scratch/users/steorra/env/omicdev/bin/python -c \
  "import omicverse as ov, inspect; print(inspect.signature(ov.airr.chain_qc))"
```

Run for every function below — all signatures reproduced verbatim from the live
`inspect.signature` output.

## Live signatures — I/O (single-cell readers), `omicverse/airr/io.py`

```python
ov.airr.read_10x_vdj(path: str) -> AnnData
ov.airr.read_airr(path) -> AnnData                      # path: str | list[str]
ov.airr.read_tracer(data, column_map: Optional[dict] = None) -> AnnData
ov.airr.from_airr_array(adata, *, airr_key: str = 'airr') -> AnnData
ov.airr.airr_obs_columns() -> list[str]
ov.airr.simulate_airr(n_cells: int = 300, n_clones: int = 40,
                      receptor: str = 'TCR', seed: int = 0) -> AnnData
```

Source-grounded behavior:
- All readers produce the same per-cell `obs` AIRR schema: `has_ir`,
  `receptor_type`, and for each of `VJ_1 / VJ_2 / VDJ_1 / VDJ_2` the fields
  `v_gene, d_gene, j_gene, c_gene, junction, junction_aa, locus,
  duplicate_count, productive` (`airr_obs_columns()` returns this exact ordered
  list — 2 cell-level + 4×9 chain fields = 38 columns).
- Within each receptor arm chains are ranked by `duplicate_count` (UMI support):
  `VJ_1 / VDJ_1` are the dominant chain, `VJ_2 / VDJ_2` the secondary.
- VJ arm = TRA/TRG/IGK/IGL; VDJ arm = TRB/TRD/IGH (`_VJ_LOCI` / `_VDJ_LOCI`).
- `read_10x_vdj` auto-detects 10x `filtered_contig_annotations.csv` (has
  `barcode` + `cdr3`) vs an AIRR `airr_rearrangement.tsv` by header.
- `from_airr_array` reads the awkward array at `obsm[airr_key]`, flattens its
  per-cell contig lists, runs the same `_contigs_to_cells` collapse, and merges
  the result into a **copy** of `adata.obs` — `.X` and the original `obs` are
  preserved. The raw contig table is kept in `uns['airr_contigs']`. This is the
  reader that matches `ov.datasets.airr_singlecell()` (Wu 2020 ships receptors
  in `obsm['airr']`).
- `read_*` functions build a minimal placeholder `AnnData` (1 dummy var);
  `from_airr_array` keeps the real GEX matrix — it is the single-cell + GEX path.

## Live signatures — chain QC, `omicverse/airr/_qc.py`

```python
ov.airr.chain_qc(adata, *, inplace: bool = True)
```

- Writes `obs['chain_pairing']` ∈ `{single pair, orphan VJ, orphan VDJ,
  multichain, no IR}` and `obs['receptor_subtype']` (e.g. `TRA+TRB`, `IGH+IGK`).
  `receptor_type` is kept from the reader.
- A cell with >1 chain in either arm is `multichain` (the doublet signal).
- Verified against tutorial cell `5735e8b8`: the Wu 2020 atlas yields
  `single pair 2593 / orphan VDJ 1330 / multichain 483 / no IR 330 /
  orphan VJ 265`; the usable filter keeps 4188 / 5001 cells.

## Live signatures — clonotypes, `omicverse/airr/_clonotype.py`

```python
ov.airr.ir_dist(adata, *, metric: str = 'identity', sequence: str = 'aa',
                cutoff: int = 0)
ov.airr.define_clonotypes(adata, *, sequence: str = 'aa',
                          key_added: str = 'clone_id')
ov.airr.define_clonotype_clusters(adata, *, metric: str = 'hamming',
                                  sequence: str = 'aa', cutoff: int = 2,
                                  key_added: str = 'cc_clone_id')
ov.airr.clonal_expansion(adata, *, target_col: str = 'clone_id',
                         clip_at: int = 4, key_added: str = 'clonal_expansion')
ov.airr.clonal_expansion_composition(adata, *, groupby: str = 'cell_type',
                                     expansion_col: str = 'clonal_expansion',
                                     normalize: str = 'index',
                                     sort_by: Optional[str] = '>= 4',
                                     drop_na_label: bool = True)
ov.airr.clonotype_network(adata, *, metric: str = 'identity',
                          sequence: str = 'aa', cutoff: int = 0,
                          min_cells: int = 1, layout_seed: int = 0)
ov.airr.clonotype_imbalance(adata, groupby: str, *,
                            target_col: str = 'clone_id',
                            case=None, control=None) -> DataFrame
```

Source-grounded behavior:
- `ir_dist` metric ∈ `{identity, hamming, levenshtein, alignment}`
  (`_METRICS` dict); `hamming` returns 1e9 for unequal-length sequences.
  Result → `uns['ir_dist']` (`sequences`, `pairs`, `metric`, `sequence`,
  `cutoff`).
- `define_clonotypes` keys on the concatenated `VJ_1 + VDJ_1` CDR3
  (`_primary_cdr3`). Writes `obs[key_added]` (categorical, `clonotype_0` is the
  largest), `obs[key_added + '_size']` — so with the default `key_added`
  the size column is **`clone_id_size`** (the tutorial reads exactly this).
  `uns['clonotype']` carries `n_clonotypes`.
- `define_clonotype_clusters` calls `ir_dist` then union-find connected
  components; writes `obs['cc_clone_id']`, `obs['cc_clone_id_size']`,
  `uns['clonotype_clusters']['n_clusters']`.
- `clonal_expansion` bins `obs[target_col]` clone size into an ordered
  categorical `1 (single)`, `2`, …, `>= clip_at`.
- `clonal_expansion_composition` is `pd.crosstab(obs[groupby],
  obs[expansion_col], normalize=normalize)`, rows sorted descending by
  `sort_by` — the table behind the "expansion across states" stacked bar.
- `clonotype_network` builds the edge set via `ir_dist`, lays out each
  connected component as a packed circle → `obsm['X_clonotype_network']`,
  `uns['clonotype_network']['n_components']`. `min_cells=2` drops singletons.
- `clonotype_imbalance` runs a per-clone 2×2 `scipy.stats.fisher_exact`,
  returns `clone_id, n_case, n_control, log2_fold_change, pvalue, pvalue_adj`
  (BH), sorted by `pvalue`. `case`/`control` default to the first two unique
  `obs[groupby]` values.

## Live signatures — repertoire metrics, `omicverse/airr/_metrics.py`

```python
ov.airr.alpha_diversity(adata, groupby: Optional[str] = None, *,
                        target_col: str = 'clone_id',
                        metric='shannon') -> DataFrame
ov.airr.repertoire_overlap(adata, groupby: str, *,
                           target_col: str = 'clone_id',
                           metric: str = 'jaccard') -> DataFrame
ov.airr.group_abundance(adata, groupby: str, *, target_col: str = 'clone_id',
                        normalize: bool = False,
                        max_cols: Optional[int] = None) -> DataFrame
ov.airr.spectratype(adata, groupby: Optional[str] = None, *,
                    chain: str = 'VDJ_1', sequence: str = 'aa') -> DataFrame
ov.airr.vdj_usage(adata, *, gene: str = 'v', chain: str = 'VDJ_1',
                  groupby: Optional[str] = None,
                  normalize: bool = True) -> DataFrame
ov.airr.clonotype_modularity(adata, cluster_key: str, *,
                             target_col: str = 'clone_id') -> DataFrame
ov.airr.summarize_by_group(data, *, group, value=None,
                           agg=('mean', 'std'), pivot=False) -> DataFrame
```

Source-grounded behavior:
- `alpha_diversity` `metric` may be a **string or a list**
  (`single = isinstance(metric, str)`); valid names
  `{shannon, normalized_shannon, inverse_simpson, gini_simpson, richness,
  d50}`. Returns one row per group with `n_cells`, `n_clonotypes` and one
  column per requested metric — verified against tutorial cells `ba74e974`
  (single metric) and `3e7f4850` (list of three).
- `normalized_shannon = H / log(richness)`; `d50` = number of top clones
  covering half the cells (`_diversity_value`).
- `repertoire_overlap` metric ∈ `{jaccard, public, morisita, cosine}`;
  returns a symmetric `n_groups × n_groups` DataFrame.
- `vdj_usage` reads `obs[f'{chain}_{gene}_gene']`; `gene` ∈ `v/d/j/c`.
- `clonotype_modularity` returns per-clone `clone_id, size,
  modularity_score, dominant_cluster` (largest single-cluster fraction),
  sorted by `size`.

## Live signatures — plotting, `omicverse/airr/plotting.py`

```python
ov.airr.clonotype_network_plot(adata, *, color: Optional[str] = None, ax=None,
                               figsize=(6, 6), size: float = 25,
                               title: str = 'Clonotype network')
ov.airr.clonal_expansion_plot(adata, groupby: str, *,
                              key: str = 'clonal_expansion',
                              normalize: bool = True, ax=None, figsize=(6, 4))
ov.airr.spectratype_plot(adata, groupby: Optional[str] = None, *,
                         chain: str = 'VDJ_1', sequence: str = 'aa',
                         ax=None, figsize=(6, 4))
ov.airr.vdj_usage_plot(adata, *, gene: str = 'v', chain: str = 'VDJ_1',
                       groupby: Optional[str] = None, top: int = 15,
                       ax=None, figsize=(8, 4))
ov.airr.repertoire_overlap_plot(adata, groupby: str, *,
                                target_col: str = 'clone_id',
                                metric: str = 'jaccard', ax=None,
                                figsize=(5, 4), cmap: str = 'viridis')
ov.airr.group_abundance_plot(adata, groupby: str, *,
                             target_col: str = 'clone_id',
                             normalize: bool = True, max_cols: int = 10,
                             ax=None, figsize=(7, 4))
```

## Live signatures — TCR specificity / motifs, `omicverse/airr/_tcr.py`

```python
ov.airr.cdr3_logo(data, *, chain: str = 'beta', kind: str = 'information',
                  trim: int = 0, ax=None, title: Optional[str] = None) -> Axes
ov.airr.annotate_antigen(data, reference: pd.DataFrame, *,
                         chain: str = 'beta', match_v: bool = False,
                         match_j: bool = False, max_distance: float = 0.0,
                         gap_penalty: float = 4.0,
                         key_added: Optional[str] = None, copy: bool = False)
ov.airr.detect_invariant(data, *, key_added: str = 'invariant_tcell',
                         require_j: bool = True)
ov.airr.usable_cdr3_mask(adata, *, chain: str = 'beta') -> pd.Series
```

Source-grounded behavior:
- `cdr3_logo` `kind` ∈ `{information, probability}`; uses `logomaker` when
  available, else a matplotlib stacked-bar fallback. Run on a single exact
  clonotype it collapses to one full-height letter per position.
- `annotate_antigen`: `max_distance == 0` is exact CDR3 matching, otherwise a
  TCRdist-radius search. `key_added` semantics — `None` (default) returns the
  annotated clonotype DataFrame only; `key_added=''` writes the bare columns
  `epitope` / `antigen` / `antigen_species` into `obs` (the tutorial uses this);
  a non-empty string prefixes them. Reference column names are auto-detected
  (CDR3 / antigen / epitope / species aliases). Beta-chain-only matching is a
  *candidate* specificity.
- `detect_invariant` applies MAIT (`TRAV1-2` + `TRAJ33/12/20`) and iNKT
  (`TRAV10/TRAV24` + `TRAJ18`) germline rules to the VJ (alpha) chain;
  `obs[key_added]` ∈ `{conventional, MAIT, iNKT, unknown}`. `unknown` = no
  alpha chain recovered (the rule needs the alpha). `require_j=False` →
  `MAIT-like` / `iNKT-like`.
- `usable_cdr3_mask` returns a boolean Series over `obs_names` — `True` where
  the chain's CDR3 column (`VDJ_1_junction_aa` for beta, `VJ_1_junction_aa` for
  alpha) cleans to a non-`None` string; used to compute the antigen-match rate
  over cells that actually carry a CDR3.

## Live signatures — datasets, `omicverse/datasets`

```python
ov.datasets.airr_singlecell(dir: str = './data') -> AnnData
ov.datasets.vdjdb_reference(dir: str = './data') -> pd.DataFrame
```

- `airr_singlecell()` downloads `wu2020_sctcr.h5ad` — the Wu et al. 2020
  tumour-infiltrating scTCR + GEX atlas: ~5001 cells × 13968 genes, raw counts
  in `.X`, receptor contigs in `obsm['airr']`, transcriptome UMAP in
  `obsm['X_umap_orig']`, study design in `obs` (`patient`, `sample`, `source`,
  `cell_type`).
- `vdjdb_reference()` downloads `vdjdb_reference.tsv.gz` — VDJdb as a DataFrame
  with `gene` (`TRA`/`TRB`), `cdr3` / `antigen_epitope`, `antigen_gene`,
  `antigen_species` columns (~88k TRB records).

## Notebook ↔ skill alignment

| Notebook section (`t_airr_01_singlecell`) | Skill section |
|---|---|
| §1 load `airr_singlecell()` + `read_10x_vdj` / `read_airr` reader table | Quick Workflow §1; Branch Selection (reader) |
| §2 `from_airr_array` — bridge `obsm['airr']` | Quick Workflow §2; Input Contract |
| §3 `chain_qc` + usable-cell filter | Quick Workflow §3; Validation |
| §4 `define_clonotypes` (exact) + `define_clonotype_clusters` (hamming, cutoff 1) | Quick Workflow §4; Branch Selection (exact vs distance) |
| §5 `clonal_expansion` + `clonal_expansion_plot` | Quick Workflow §5 |
| §6 `clonotype_network` (`min_cells=2`) + `clonotype_network_plot` | Quick Workflow §6; Branch Selection (`min_cells`) |
| §7 `alpha_diversity` (list metric) + `repertoire_overlap` / `repertoire_overlap_plot` | Quick Workflow §7; Branch Selection (diversity / overlap metric) |
| §8 `vdj_usage` / `vdj_usage_plot` | Quick Workflow §7; reference.md |
| §9 `clonal_expansion_composition` + clone size on UMAP | Quick Workflow §10; Minimal Execution Patterns |
| §10 `detect_invariant` (MAIT/iNKT) | Quick Workflow §10; Branch Selection (`require_j`) |
| §11 `clonotype_imbalance` (Tumor vs Blood, Fisher) | Quick Workflow §8 |
| §12 `clonotype_modularity` (`cluster_key='cell_type'`) | Quick Workflow §8; Validation |
| §13 `cdr3_logo` (whole repertoire + single clonotype) | Quick Workflow §9; Validation |
| §14 `annotate_antigen` vs VDJdb + `usable_cdr3_mask` | Quick Workflow §9; Branch Selection (`max_distance`) |
| §15 synthesis recipe | reference.md (condensed recipe) |

## Reviewer-Run Empirical Checks

- All cited names resolve on the lazy registry:
  `from omicverse.airr import (read_10x_vdj, read_airr, read_tracer,
  from_airr_array, airr_obs_columns, simulate_airr, chain_qc, ir_dist,
  define_clonotypes, define_clonotype_clusters, clonal_expansion,
  clonal_expansion_composition, clonotype_network, clonotype_imbalance,
  alpha_diversity, repertoire_overlap, group_abundance, spectratype,
  vdj_usage, clonotype_modularity, summarize_by_group, cdr3_logo,
  annotate_antigen, detect_invariant, usable_cdr3_mask,
  clonotype_network_plot, clonal_expansion_plot, spectratype_plot,
  vdj_usage_plot, repertoire_overlap_plot, group_abundance_plot)` ✓
- `ov.datasets.airr_singlecell` / `ov.datasets.vdjdb_reference` importable ✓
- Every signature in this document was produced by live `inspect.signature`
  against the installed package; the parameter lists in `SKILL.md` and
  `reference.md` are copied from that output.
- The `clone_id` → `clone_id_size` size-column naming was confirmed by reading
  `define_clonotypes` (`obs[f"{key_added}_size"]`) and matched against the
  tutorial, which reads `tcr.obs['clone_id_size']` directly.
- No live smoke run executed in this skill's writing pass — the Wu 2020 atlas
  + VDJdb (both shipped via `ov.datasets`) are the established acceptance
  vehicle for the tutorial and would serve as the future smoke target. See
  `acceptance.json` (`smoke_mode: skipped`).
