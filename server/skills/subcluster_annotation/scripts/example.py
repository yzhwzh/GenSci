"""subcluster_annotation — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata, scanpy as sc
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
# Sub-cluster a specific cell type
ct = 'Epithelial'  # adjust as needed
sub = adata[adata.obs['CellType'] == ct].copy()
sc.pp.neighbors(sub)
sc.tl.leiden(sub, resolution=0.5)
print(json.dumps({'celltype': ct, 'n_subclusters': len(sub.obs['leiden'].unique())}))
