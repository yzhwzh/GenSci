---
name: differential_expression
description: "DEG between two groups using OmicVerse. Run via execute_python."
title: "Differential Expression Analysis"
---

# Differential Expression Analysis

Uses OV `ov.single.DEG` to find differentially expressed genes.

## Usage via execute_python

DEG on large datasets (>50K cells) takes 1-5 minutes. Inform the user before running.

`_rp` = file path, `adata` = pre-loaded AnnData:

```python
import json, scanpy as sc, numpy as np
# Fast DEG using scanpy's rank_genes_groups (t-test is faster than wilcoxon)
sc.tl.rank_genes_groups(adata, groupby='Group', method='t-test',
                        groups=['Disease'], reference='Control', n_genes=50)
res = adata.uns['rank_genes_groups']
genes = res['names']['Disease'][:20]
scores = res['scores']['Disease'][:20]
pvals_adj = res['pvals_adj']['Disease'][:20]
logfc = res['logfoldchanges']['Disease'][:20]
deg_list = [{'gene': genes[i], 'score': float(scores[i]),
             'padj': float(pvals_adj[i]), 'log2FC': float(logfc[i])} for i in range(len(genes))]
print(json.dumps({'n_deg': len(deg_list), 'results': deg_list}, ensure_ascii=False))
```

## Tutorial

https://omicverse.readthedocs.io/en/latest/Tutorials-single/t_deg_single.html
