import scanpy as sc
import pandas as pd
import numpy as np
import os, warnings, sys
warnings.filterwarnings('ignore')

genes = {
    'SLC3A2': 'ENSG00000168003',
    'TFRC':   'ENSG00000072274'
}

tissue_files = sorted([f for f in os.listdir('.') if f.endswith('.h5ad')])
results = []

for i, fname in enumerate(tissue_files):
    # Extract tissue name: e.g. "35549404.Bladder.Tabula.h5ad" -> "Bladder"
    tissue = fname.split('.')[1]
    print(f"[{i+1}/{len(tissue_files)}] Processing {tissue}...", flush=True)
    try:
        adata = sc.read(fname)
    except Exception as e:
        print(f"  ERROR reading: {e}", flush=True)
        continue

    # Check which genes exist
    gene_ids = list(genes.values())
    gene_symbols = list(genes.keys())
    available = [g for g in gene_ids if g in adata.var_names]
    if not available:
        print(f"  No target genes found, skipping", flush=True)
        continue

    # Get gene symbols for available genes
    idx = adata.var_names.get_indexer(available)
    avail_symbols = adata.var['feature_name'].iloc[idx].tolist()
    
    # Cell type column
    ct_col = 'CellType'
    if ct_col not in adata.obs.columns:
        print(f"  No CellType column, skipping", flush=True)
        continue

    # Subset expression matrix
    expr = adata[:, available].X
    if hasattr(expr, 'toarray'):
        expr = expr.toarray()
    elif hasattr(expr, 'todense'):
        expr = expr.todense()
    expr = np.asarray(expr)
    
    cell_types = adata.obs[ct_col].values
    
    # Per cell type computation
    for ct in np.unique(cell_types):
        mask = cell_types == ct
        ct_expr = expr[mask]
        n_cells = ct_expr.shape[0]
        
        for j, sym in enumerate(avail_symbols):
            vals = ct_expr[:, j]
            # Some genes may have all-zero; compute anyway
            mean_val = float(np.mean(vals))
            median_val = float(np.median(vals))
            std_val = float(np.std(vals))
            prop = float(np.mean(vals > 0))
            
            results.append({
                'Tissue': tissue,
                'CellType': ct,
                'Gene': sym,
                'N_cells': n_cells,
                'Mean': round(mean_val, 4),
                'Proportion': round(prop, 4),
                'Median': round(median_val, 4),
                'Std': round(std_val, 4)
            })
    
    del adata

df = pd.DataFrame(results)
print(f"\nTotal records: {len(df)}")
print(f"Tissues covered: {df['Tissue'].nunique()}")
print(f"Cell types covered: {df['CellType'].nunique()}")

# Save
out = '/data/yuanwuzhou/102.ClaudeCode/06.GenSci/Data/Human/Health/SLC3A2_TFRC_tissue_celltype_stats.csv'
df.to_csv(out, index=False)
print(f"\nSaved to: {out}")
print("\n--- Preview ---")
print(df.head(10).to_string())
print("\n--- Summary per gene ---")
print(df.groupby('Gene').agg({'Tissue': 'nunique', 'CellType': 'nunique', 'N_cells': 'sum'}).to_string())
