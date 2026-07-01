---
name: differential_expression
description: "DEG between two groups using OmicVerse. Run via execute_python."
title: "Differential Expression Analysis"
---

# Differential Expression Analysis

Uses OV `ov.single.DEG` to find differentially expressed genes.

## Usage via execute_python

`_rp` = file path, `adata` = pre-loaded AnnData (change group names as needed):

```python
import json, omicverse as ov
# adata.obs['Group'] has: ['ILD','HD','SRC','Other'] — adjust to your data
deg = ov.single.DEG(adata, condition='Group',
                    ctrl_group='ControlName', test_group='DiseaseName',
                    method='wilcoxon')
deg.run(celltype_key='_all')  # omit for per-cell-type
res = deg.get_results()
top = res.head(20).to_dict('records')
print(json.dumps({'n_deg': len(top), 'results': top}))
```

## Tutorial

https://omicverse.readthedocs.io/en/latest/Tutorials-single/t_deg_single.html
