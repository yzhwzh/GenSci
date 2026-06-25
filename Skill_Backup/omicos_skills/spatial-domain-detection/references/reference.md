# Quick commands: Spatial domain detection

## Entry A — unified dispatcher

```python
import omicverse as ov

ov.space.clusters(
    adata,
    methods=['STAGATE'],
    methods_kwargs={'STAGATE': {'rad_cutoff': 200, 'num_epoch': 1000}},
    spatial_key='spatial',
)
# embedding lands in adata.obsm['STAGATE']
ov.utils.cluster(adata, use_rep='STAGATE', method='mclust', n_components=7)
```

## Entry B — direct STAGATE

```python
stagate = ov.space.pySTAGATE(
    adata,
    num_batch_x=3, num_batch_y=3,
    spatial_key=['X', 'Y'],          # obs columns — see gotcha in SKILL.md
    rad_cutoff=200, num_epoch=1000, lr=0.001,
    hidden_dims=[512, 30],
    device='cuda:0',
)
stagate.train()
stagate.predicted()                  # → adata.obsm['STAGATE'], adata.layers['STAGATE_ReX']

ov.utils.cluster(adata, use_rep='STAGATE', method='mclust', n_components=7)
```

## GraphST (embedding precalculated → cluster)

```python
# GraphST embedding must already exist (e.g. via ov.space.clusters(methods=['GraphST']))
ov.utils.cluster(adata, use_rep='graphst|original|X_pca',
                 method='mclust', n_components=7)
```

## CAST

```python
ov.space.CAST(adata, sample_key=None, basis='spatial', layer='norm_1e4')
```

## Merge over-segmented domains

```python
ov.space.merge_cluster(adata, groupby='mclust', use_rep='STAGATE',
                       threshold=0.05, plot=True, start_idx=0)
# parameter is `threshold` (dendrogram distance cutoff), NOT `resolution`
```

## Spatial neighbor graph

```python
ov.space.Cal_Spatial_Net(adata, rad_cutoff=200, model='Radius')   # Visium grid
ov.space.Cal_Spatial_Net(adata, k_cutoff=20, model='KNN')         # Xenium / irregular
```

## n_components sweep when domain count is unknown

```python
for k in (5, 7, 9):
    ov.utils.cluster(adata, use_rep='STAGATE', method='mclust',
                     n_components=k, key_added=f'domain_k{k}')
# then plot each with spatial-publication-plots and let the user pick
```

## Troubleshooting

- Domains come out salt-and-pepper → the spatial graph wasn't used; you
  clustered expression only. Re-run through STAGATE/GraphST/CAST (step 1).
- `mclust` errors about R / rpy2 → you're on an old code path; current OmicVerse
  `method='mclust'` is pure-Python. Update OmicVerse; do not install R.
- STAGATE / GraphST `ImportError` (torch / torch_geometric) → env lacks the
  torch stack; fall back to CAST or BINARY, or install the torch stack.
- STAGATE embedding collapses / training diverges → check `obsm['spatial']`
  exists and is float64; lower `lr` (try 5e-4); confirm `spatial_key` points at
  where the coordinates actually live.
- `device='cuda:0'` but no GPU → auto-falls-back to CPU; expect slow training on
  large runs.
