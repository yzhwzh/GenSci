"""Fast DEG using scanpy rank_genes_groups — run via execute_python."""
import json, scanpy as sc, numpy as np

# adata has obs columns: Group (ILD/HD/SRC/Other), CellType, etc.
# Use t-test (fast) instead of wilcoxon (slow on large data)

sc.tl.rank_genes_groups(adata, groupby='Group', method='t-test',
                        groups=['ILD'], reference='HD', n_genes=50)

res = adata.uns['rank_genes_groups']
group = 'ILD'
genes = res['names'][group][:20]
logfc = res['logfoldchanges'][group][:20] if res['logfoldchanges'] else []
pvals_adj = res['pvals_adj'][group][:20]

deg_list = []
for i in range(len(genes)):
    deg_list.append({
        'gene': genes[i],
        'log2FC': float(logfc[i]) if i < len(logfc) and logfc[i] is not None else 0,
        'padj': float(pvals_adj[i]) if i < len(pvals_adj) else 1,
    })

print(json.dumps({'method': 't-test', 'n_deg': len(deg_list),
                   'ctrl': 'HD', 'test': group, 'results': deg_list}, ensure_ascii=False))
