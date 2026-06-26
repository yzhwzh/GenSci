"""trajectory_inference — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
# PAGA trajectory
ov.single.paga(adata, group_key='CellType')
print(json.dumps({'status': 'completed', 'n_clusters': len(adata.obs['CellType'].unique())}))
