"""pathway_enrichment — OmicVerse tutorial reference."""
import json, omicverse as ov, anndata
ov.settings.cpu_gpu_mixed_init()
adata = anndata.read_h5ad(real_path)
gene_list = ['ACE2', 'TMPRSS2', 'VWF']
result = ov.single.pathway_enrichment(adata, genes=gene_list, organism='Human')
print(json.dumps({'status': 'completed', 'genes': len(gene_list)}))
