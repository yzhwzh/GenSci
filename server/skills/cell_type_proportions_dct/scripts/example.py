"""Example: cell_type_proportions_dct. Run via execute_python tool."""
import json, omicverse as ov, anndata, numpy as np

real_path = '/path/to/data.h5ad'
adata = anndata.read_h5ad(real_path, backed="r")

# Your analysis code here
# Original function: cell_type_proportions_dct
# See SKILL.md for usage
