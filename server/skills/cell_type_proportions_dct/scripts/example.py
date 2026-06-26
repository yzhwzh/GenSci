"""cell_type_proportions_dct — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
dct = ov.single.DCT(adata, condition='Group', ctrl_group='Control', test_group='Disease')
dct.run()
print(json.dumps({'status': 'completed', 'n_cell_types': len(adata.obs['CellType'].unique())}))
