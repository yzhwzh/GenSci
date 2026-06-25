# Source grounding — `ov.pp.ambient`

Signatures and behaviour below were obtained by `inspect.signature`
against the installed `omicverse` package and by direct reads of
`omicverse/pp/ambient/{__init__,_ambient,_diagnostics,_plotting}.py`,
cross-checked cell-by-cell against
`omicverse_guide/docs/Tutorials-single/t_ambient_rna.ipynb`.

## Module layout

`ov.pp.ambient` is a sub-package of `ov.pp`. Its `__init__.py` is light
— native backend imports are deferred to call time — so importing
`omicverse` hydrates the six `@register_function` decorators without
importing `pysoupx` / `pydecontx` / `pyfastcar` / `pysccdc`. A method
is only imported when its `method=` is requested; a missing backend
raises a clean `ImportError` naming `pip install omicverse[ambient]`.

## Inspected signatures

```text
remove_ambient(adata, *, method='soupx', raw=None, layer=None,
               cluster_key=None, copy=False, keep_raw_layer=True,
               raw_layer_name='ambient_raw', check_integrity=True,
               verbose=False, **kwargs)

estimate_contamination(adata, *, method='decontx', raw=None, layer=None,
                       cluster_key=None,
                       obs_key='ambient_contamination_est',
                       verbose=False, **kwargs)

ambient_negative_marker_check(adata, marker, celltype_key, *,
                              raw_layer=None, corrected_layer=None,
                              positive_celltypes=None)

count_integrity_check(raw, corrected, *, raw_layer=None,
                      corrected_layer=None, tol=1e-6,
                      raise_on_fail=False)

contamination_report(adata, *, uns_key='ambient')

plot_contamination(adata, *, obs_key='ambient_contamination',
                   groupby=None, bins=40, figsize=(5, 3.5),
                   color='#4C72B0', ax=None)
```

Dataset loaders:

```text
pbmc_raw_10x(dir='./data', raw_droplets=False)
    -> AnnData                 when raw_droplets=False  (cells only)
    -> (AnnData, AnnData)      when raw_droplets=True   (cells, raw)

hgmm_mixture(dir='./data', raw_droplets=False)
    -> AnnData | (AnnData, AnnData)   same contract
```

## Method registry (from `_ambient.py`)

```python
_NATIVE_METHODS = ("soupx", "decontx", "fastcar", "sccdc")
_DL_METHODS     = ("cellbender", "scar")
_ALL_METHODS    = _NATIVE_METHODS + _DL_METHODS
```

- `remove_ambient` accepts all six; an unknown `method` raises
  `ValueError` listing `_ALL_METHODS`.
- `estimate_contamination` accepts the four native methods only; a DL
  method raises `ValueError`.
- `cellbender` / `scar` raise `NotImplementedError` from
  `remove_ambient` — they are routed to their own CLIs, not run here.

## Per-method input requirements (from the `_run_*` helpers)

- `_run_soupx` — raises `ValueError` if `raw is None`. `cluster_key`
  optional (drives autoEstCont rho estimation).
- `_run_fastcar` — raises `ValueError` if `raw is None`. No
  `cluster_key`.
- `_run_decontx` — reads `adata.obs[cluster_key]` as the EM cluster
  labels; `cluster_key` (or `obs['clusters']`) is mandatory, `raw`
  ignored.
- `_run_sccdc` — needs `cluster_key`; corrects only the GCG set, so
  `n_genes_corrected` is `len(gcgs)` — intentionally small.

`_resolve_clusters` falls back to `obs['clusters']` when `cluster_key`
is omitted and raises `ValueError` if neither is present.

## Write contract — what `remove_ambient` mutates

Operating in place (or on the copy when `copy=True`):

| target | content |
|---|---|
| `adata.X` (or `layers[layer]`) | corrected counts (`csr_matrix`) |
| `adata.layers['ambient_raw']` | pre-correction counts — only when `keep_raw_layer=True` (default); name is `raw_layer_name` |
| `adata.obs['ambient_contamination']` | per-cell contamination fraction, `float`, in `[0, 1]` |
| `adata.uns['ambient']` | dict: `method`, `contamination_fraction` (mean), `n_genes_corrected`, `count_integrity` |

`estimate_contamination` writes only `obs['ambient_contamination_est']`
and returns the same values as a `pandas.Series`; it does **not**
touch `.X`, `.layers` or `.uns`.

## Audit-helper return shapes

- `ambient_negative_marker_check` → `DataFrame` indexed by cell type,
  columns `n_cells`, `raw_mean`, `corrected_mean`, `fold_reduction`;
  aggregate over the negative cell types in `.attrs['summary']`.
- `count_integrity_check` → `dict` of pass/fail diagnostics; with
  `raise_on_fail=True` a violation raises instead of returning.
- `contamination_report` → prints; no return value.
- `plot_contamination` → a Matplotlib `Axes`; histogram by default,
  per-group box plot when `groupby=` names an `obs` column.

## Tutorial-grounded numbers

From `t_ambient_rna.ipynb` on the real `pbmc_raw_10x` / `hgmm_mixture`
datasets (reference values, not asserted invariants):

- PBMC mean `contamination_fraction`: SoupX 0.010, DecontX 0.086,
  FastCAR 0.094, scCDC 0.132.
- hgmm cross-species read fraction: raw 0.75% → SoupX 0.42%,
  FastCAR 0.42%, DecontX 0.47%, scCDC 0.73%.

scCDC removes the least by design (GCG-only correction); SoupX is the
gentlest global method. Both behaviours are expected, not defects.

## Compatibility notes

- `ov.pp.ambient` and the `omicverse[ambient]` extra ship from the
  `ov.pp.ambient` module addition (omicverse 2.2.1rc1+). On older
  installs `ov.pp.ambient` is absent — check
  `hasattr(ov.pp, 'ambient')` and advise an upgrade if missing.
- The native backends are pip packages (`pysoupx`, `pydecontx`,
  `pyfastcar`, `pysccdc`); the import error message is the source of
  truth for the install command.
- `remove_ambient` runs `count_integrity_check` internally when
  `check_integrity=True` (default). Keep it on — it is the cheap
  guard against an inverted or mis-fed correction.
