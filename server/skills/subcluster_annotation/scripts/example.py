"""Example: subcluster_annotation. Run via execute_python tool."""
import json, omicverse as ov, anndata, numpy as np

real_path = '/path/to/data.h5ad'
adata = anndata.read_h5ad(real_path, backed="r")

# Your analysis code here
# Original function: subcluster_annotation
# See SKILL.md for usage
