"""multiomics_integration — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
# SIMBA integration
result = ov.single.simba_integrate(adata)
print(json.dumps({'status': 'completed'}))
