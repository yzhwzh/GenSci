# Reference — `ov.pp.ambient`

Per-method behaviour, the `uns['ambient']` schema, and the standalone
backend packages behind the OmicVerse ambient-RNA removal module.

## What ambient RNA is

In droplet scRNA-seq, cells lysed during dissociation and library prep
release their mRNA into the cell suspension. This cell-free "soup" is
co-encapsulated into **every** droplet — empty ones and real-cell ones
alike — and reverse-transcribed alongside the cell's own transcripts.
The soup is typically a few percent of UMIs but can exceed 10–20% in
stressed or necrotic samples. Because the soup composition is dominated
by whatever cell type was most abundant (or most fragile), it shows up
as that cell type's markers leaking into every other cluster:
haemoglobin genes outside erythroid cells, a tumour clone's markers in
infiltrating immune cells, and so on. Ambient removal estimates the
soup and subtracts it.

## The four native methods

All four are pure-Python re-implementations of the canonical R /
Bioconductor decontamination tools, R-parity-tested against the
originals. They install together with `pip install omicverse[ambient]`.

### `soupx` — `pysoupx`

Port of [SoupX](https://github.com/constantAmateur/SoupX) (Young &
Behjati, *GigaScience* 2020). Estimates the soup expression profile
directly from the **empty droplets** in the raw unfiltered matrix,
estimates a per-cell contamination fraction `rho`, then subtracts a
constrained multinomial estimate of the soup from each cell.

- **Needs**: `raw=` (unfiltered matrix with empty droplets).
- **`cluster_key=`**: optional — enables `autoEstCont`, SoupX's
  automatic rho estimation from cluster-specific marker genes. Without
  it, rho is estimated globally.
- **Character**: gentle and interpretable; the de-facto community
  default. Tends to **under**-correct very clean datasets, which is
  the safe failure mode.

### `fastcar` — `pyfastcar`

Port of [FastCAR](https://github.com/LungCellAtlas/FastCAR). A
deterministic per-gene ambient subtraction: from the empty-droplet
profile it derives a per-gene ambient expression level and subtracts
it, gated by hard cutoffs (`empty_droplet_cutoff`, the UMI threshold
defining "empty").

- **Needs**: `raw=` (unfiltered matrix with empty droplets). No
  clustering.
- **Character**: very fast, fully deterministic, no model fitting.
  Sensitive to the cutoff choice — tune `empty_droplet_cutoff` via
  `**kwargs` if the barcode-rank knee is unusual.

### `decontx` — `pydecontx`

Port of [DecontX](https://github.com/campbio/celda) (Yang et al.,
*Genome Biology* 2020), part of the `celda` package. A variational-EM
two-component mixture: each cell's counts are modelled as a blend of
its own cluster's expression distribution and a contamination
distribution; the EM fit yields a per-cell contamination fraction.

- **Needs**: `cluster_key=` (per-cluster expression priors). **No
  empty droplets required** — this is the method for a public,
  already-filtered `.h5ad`.
- **Character**: per-cell variational estimate; can **over**-correct
  when the clustering is poor (too coarse), since it then has the
  wrong "native" profile to contrast against.

### `sccdc` — `pysccdc`

Port of [scCDC](https://github.com/ZJU-UoE-CCW-LAB/scCDC) (Wang et
al., 2024). An entropy-based method that first identifies
**Global-Contamination-causing Genes (GCGs)** — genes whose expression
entropy across clusters flags them as soup-driven — and corrects
**only** those genes, leaving the rest untouched.

- **Needs**: `cluster_key=`. No empty droplets.
- **Character**: deliberately conservative — an explicit anti-over-
  correction design. Corrects few genes, so it leaves diffuse soup in
  place; pick it when protecting real biological markers matters more
  than maximal soup removal.

## The two deep-learning options (not bundled)

`remove_ambient(method='cellbender')` and `method='scar'` raise
`NotImplementedError` by design. Both are heavyweight, GPU-bound, and
ship their own tooling:

- **CellBender** (`remove-background`) — a deep generative model that
  jointly calls cells and removes background; generally the strongest
  in published benchmarks. Run its own CLI on the raw 10x `.h5`, then
  load the output with `ov.read`.
- **scAR** — a deep ambient-denoising autoencoder; install and run
  directly.

The module keeps these wrappers thin on purpose: bundling multi-GB GPU
dependencies into `omicverse[ambient]` would defeat the lightweight,
pip-installable design of the four native backends.

## The `uns['ambient']` record

`remove_ambient` writes a dict to `adata.uns['ambient']`:

| key | meaning |
|---|---|
| `method` | the backend used (`'soupx'`, `'decontx'`, …) |
| `contamination_fraction` | **mean** per-cell contamination fraction |
| `n_genes_corrected` | number of genes whose counts changed |
| `count_integrity` | the `count_integrity_check` result dict |

`obs['ambient_contamination']` holds the **per-cell** contamination
fraction (the per-cell `rho`); `layers['ambient_raw']` holds the
pre-correction counts (kept when `keep_raw_layer=True`, the default).

For `n_genes_corrected`: SoupX/DecontX/FastCAR touch most expressed
genes; scCDC reports only the GCG count — a small number is expected
and correct for scCDC, not a sign it failed.

## `estimate_contamination` vs `remove_ambient`

`estimate_contamination` runs the same estimation step but **does not
modify counts** — it only writes `obs['ambient_contamination_est']`
and returns a `Series`. Use it as a cheap pre-flight: if the estimated
fraction is negligible across all cells, correction may not be worth
the risk of over-correction. It supports the four native methods only
(`decontx` is the default, since it needs nothing but a clustering).

## Auditing a correction

### `ambient_negative_marker_check(adata, marker, celltype_key, ...)`

Pick a gene a cell type genuinely does not express. The returned
`DataFrame` has one row per cell type with `n_cells`, `raw_mean`,
`corrected_mean` and `fold_reduction`. A correct decontamination shows
a large `fold_reduction` in the negative cell types and a small one in
the cell type that truly expresses the marker. `positive_celltypes=`
names the truly-expressing types so `.attrs['summary']` can aggregate
the negative set separately. Classic negative markers: `HBB` / `HBA1`
outside erythroid cells; `PPBP` outside platelets/megakaryocytes.

### `count_integrity_check(raw, corrected, ...)`

Verifies the corrected matrix never exceeds raw (decontamination only
subtracts). Returns a pass/fail diagnostic dict. `remove_ambient`
calls this internally when `check_integrity=True` (default) and stores
the result in `uns['ambient']['count_integrity']`; call it standalone
to re-check after any manual matrix edit. `raise_on_fail=True` turns a
failure into an exception.

### Species-mixing ground truth

`ov.datasets.hgmm_mixture(raw_droplets=True)` is a human + mouse
cell-mixing experiment. A human cell's mouse-gene counts (and vice
versa) can only be soup — a ground truth no method sees while fitting.
Measure the mean cross-species read fraction before and after
correction; every backend should reduce it. On PBMC-grade soup the raw
fraction is ~0.75%; SoupX / FastCAR pull it to ~0.42%, DecontX to
~0.47%, and scCDC moves it least (~0.73%) — consistent with scCDC's
conservative GCG-only design.

## Standalone backend packages

The four backends are independent PyPI packages, each with its own
R-parity test suite against the original R package:

| backend | PyPI | upstream R package |
|---|---|---|
| `pysoupx` | `pip install pysoupx` | SoupX |
| `pydecontx` | `pip install pydecontx` | DecontX (celda) |
| `pyfastcar` | `pip install pyfastcar` | FastCAR |
| `pysccdc` | `pip install pysccdc` | scCDC |

`pip install omicverse[ambient]` pulls all four. They are pure-Python
(no rpy2, no R runtime) and lightweight.
