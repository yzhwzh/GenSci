"""Export tables to CSV.
Usage: python3 export_tables.py <data.h5ad> <table_type> [gene]
"""
import sys, pandas as pd, scanpy as sc
adata = sc.read_h5ad(sys.argv[1])
ttype = sys.argv[2] if len(sys.argv) > 2 else 'cell_counts'
if ttype == 'cell_counts':
    ct = adata.obs.groupby(['CellType', 'Group']).size().unstack(fill_value=0)
    ct.to_csv('cell_type_counts.csv')
    print(ct)
elif ttype == 'expression':
    gene = sys.argv[3] if len(sys.argv) > 3 else 'FAP'
    expr = pd.DataFrame({gene: adata[:, gene].X.toarray().flatten(), 'CellType': adata.obs['CellType'].values, 'Group': adata.obs['Group'].values})
    expr.to_csv(f'{gene}_expression.csv', index=False)
    print(f'Saved {gene}_expression.csv')
