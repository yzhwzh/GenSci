"""cell_communication — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
result = ov.single.run_cellphonedb_v5(adata, celltype_key='CellType', pvalue=0.05)
print(json.dumps({'n_interactions': len(result) if result else 0}))
