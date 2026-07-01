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
import json, omicverse as ov
# Adjust group names to your data (e.g. ILD/HD, Disease/Control)
deg = ov.single.DEG(adata, condition='Group',
                    ctrl_group='Control', test_group='Disease',
                    method='wilcoxon')
deg.run(celltype_key='_all')
res = deg.get_results()
top = res.head(20).to_dict('records')
print(json.dumps({'n_deg': len(top), 'results': top}))
```

## Tutorial

https://omicverse.readthedocs.io/en/latest/Tutorials-single/t_deg_single.html
