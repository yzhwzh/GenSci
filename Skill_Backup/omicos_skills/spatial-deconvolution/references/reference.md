# Quick commands: Spatial deconvolution

## The unified four-step workflow

```python
import omicverse as ov

# 1. init — ONLY adata_sp + adata_sc (no celltype_key / result_dir / method here)
decov_obj = ov.space.Deconvolution(adata_sc=adata_sc, adata_sp=adata_sp)

# 2. preprocess scRNA reference
decov_obj.preprocess_sc(mode='shiftlog|pearson', n_HVGs=3000, target_sum=1e4)

# 3. preprocess spatial (SVG selection + normalisation)
decov_obj.preprocess_sp(mode='pearsonr', n_svgs=3000, target_sum=1e4)

# 4. deconvolution — method + celltype_key_sc go HERE
decov_obj.deconvolution(method='Tangram', celltype_key_sc='Subset',
                        tangram_kwargs={'mode': 'cells', 'num_epochs': 500,
                                        'device': 'cuda:0'})

result = decov_obj.adata_cell2location          # spot × celltype proportions
```

## Tangram

```python
decov_obj.deconvolution(
    method='Tangram', celltype_key_sc='Subset',
    tangram_kwargs={'mode': 'cells', 'num_epochs': 500, 'device': 'cuda:0'},
)
# mode='clusters' is faster / lower-res than mode='cells'
```

## cell2location

```python
decov_obj.deconvolution(
    method='cell2location', celltype_key_sc='Subset',
    N_cells_per_location=30, detection_alpha=200,
    cell2location_scrna_kwargs={'max_epochs': 250},
    cell2location_spatial_kwargs={'max_epochs': 30000},
)
```

## FlashDeconv (atlas-scale, CPU)

```python
decov_obj.deconvolution(
    method='FlashDeconv', celltype_key_sc='Subset',
    flashdeconv_kwargs={
        'sketch_dim': 512,            # raise to 1024 for Visium HD 2µm
        'lambda_spatial': 10.0,       # raise for noisy / sparse data
        'n_hvg': 3000,
        'n_markers_per_type': 50,
    },
)
# extras: decov_obj.adata_sp.obsm['flashdeconv'] (proportions DataFrame)
#         decov_obj.adata_sp.obs['flashdeconv_dominant'] (dominant type per spot)
```

## RCTD

```python
decov_obj.deconvolution(method='RCTD', celltype_key_sc='Subset',
                        rctd_kwargs={...})
```

## Result accessors

```python
decov_obj.adata_cell2location          # unified spot × celltype proportions (all backends)
decov_obj.method                       # which backend ran
decov_obj.tangram_model                # trained Tangram model (Tangram only)
decov_obj.adata_impute                 # imputed full-gene expression (after .impute())
decov_obj.adata_sp.obsm['flashdeconv'] # FlashDeconv proportions DataFrame
```

## Save / load (skip re-training)

```python
# save
ov.utils.save(decov_obj.tangram_model, 'result/model/tangram_model.pkl')
decov_obj.adata_sc.write('result/model/tangram_adata_sc.h5ad')
decov_obj.adata_sp.write('result/model/tangram_adata_sp.h5ad')

# reload
decov_obj = ov.space.Deconvolution(
    adata_sc=ov.read('result/model/tangram_adata_sc.h5ad'),
    adata_sp=ov.read('result/model/tangram_adata_sp.h5ad'))
decov_obj.load_tangram_model('result/model/tangram_model.pkl')
decov_obj.tangram_inference()
decov_obj.impute(method='Tangram')

# cell2location reload
decov_obj.load_cell2location_model('result/model/cell2location/')
```

## Plot the composition (see spatial-publication-plots)

```python
import matplotlib as mpl
celltype_list = ['B_naive', 'T_CD4+_naive', 'B_plasma', 'Endo', 'FDC']
color_dict = dict(zip(adata_sc.obs['Subset'].cat.categories,
                      adata_sc.uns.get('Subset_colors', []))) or None

with mpl.rc_context({'figure.figsize': (6, 6), 'axes.grid': False}):
    fig = ov.pl.plot_spatial(
        adata=decov_obj.adata_cell2location,
        color=celltype_list, labels=celltype_list,
        show_img=True, style='fast', max_color_quantile=0.992,
        circle_diameter=4, colorbar_position='right', palette=color_dict)

# pie charts per spot (crop first for legibility)
adata_cropped = ov.space.crop_space_visium(
    decov_obj.adata_cell2location, crop_loc=(0, 0), crop_area=(500, 1000),
    library_id=list(decov_obj.adata_cell2location.uns['spatial'].keys())[0], scale=1)
fig, ax = plt.subplots(figsize=(8, 4))
sc.pl.spatial(adata_cropped, basis='spatial', color=None, size=1.3,
              img_key='hires', ax=ax, show=False)
ov.pl.add_pie2spatial(adata_cropped, img_key='hires',
                      cell_type_columns=celltype_list, ax=ax, colors=color_dict,
                      pie_radius=10, remainder='gap', ncols=4, alpha=0.8)
```

## Starfysh standalone module (optional)

```python
from omicverse.external.starfysh import AA, utils, plot_utils, post_analysis
adata, adata_normed = utils.load_adata(data_folder=data_path,
                                       sample_id=sample_id, n_genes=2000)
model, loss = utils.run_starfysh(visium_args, n_repeats=n_repeats,
                                 epochs=epochs, device=device)
```

## Troubleshooting

- Constructor `TypeError` on `celltype_key` / `result_dir` / `method` → those
  are not constructor args; the constructor takes only `adata_sp` + `adata_sc`.
  `method` + `celltype_key_sc` go to `deconvolution()`.
- Backends train on a tiny gene set → gene IDs not harmonised between
  `adata_sc` and `adata_sp` (Ensembl vs symbol) — fix with `gene-id-conversion`
  before deconvolution.
- `KeyError` on `celltype_key_sc` → the column name doesn't exist in
  `adata_sc.obs` — list `adata_sc.obs.columns` and pass the real one.
- cell2location runs for hours on a huge dataset → wrong backend for the scale;
  switch to `method='FlashDeconv'`.
- `ImportError` torch / scvi-tools / R → backend dependency missing;
  `kernel_install` it or switch backends.
- Proportions look uniform across the tissue → reference mismatch (wrong tissue
  / condition) or too-aggressive HVG/SVG subsetting — check the gene overlap and
  the reference's relevance.
