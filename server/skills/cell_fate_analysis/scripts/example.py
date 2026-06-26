"""cell_fate_analysis — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
fate = ov.single.Fate(adata, pseudotime_col='dpt_pseudotime')
genes = fate.find_fate_genes()
print(json.dumps({'status': 'completed', 'n_fate_genes': len(genes)}))
