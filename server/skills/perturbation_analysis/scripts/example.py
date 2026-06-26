"""perturbation_analysis — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
target = 'ACE2'  # gene to perturb
result = ov.single.perturbation(adata, target_gene=target, perturbation_type='ko')
print(json.dumps({'target': target, 'n_affected': len(result)}))
