"""gene_regulatory_network — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
# SCENIC analysis
scenic = ov.single.SCENIC(adata)
result = scenic.run()
print(json.dumps({'status': 'completed', 'n_regulons': result}))
