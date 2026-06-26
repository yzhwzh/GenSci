"""Example: AUCell pathway scoring for execute_python tool."""
import json, omicverse as ov, anndata, numpy as np

real_path = '/path/to/data.h5ad'
adata = anndata.read_h5ad(real_path, backed='r')
if 'log1p' not in adata.uns:
    adata.uns['log1p'] = {'base': None}

gene_list = ['BAX', 'BCL2', 'CASP3', 'CASP8', 'CASP9', 'CYCS', 'APAF1']
found = [g for g in gene_list if g in adata.var_names]

result = ov.single.aucell(adata, {f'apoptosis': found})
print(json.dumps({'geneset': 'apoptosis', 'genes_found': len(found), 'n_cells': adata.n_obs}))
