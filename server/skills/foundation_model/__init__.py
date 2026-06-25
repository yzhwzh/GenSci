"""Skill: foundation_model"""
from __future__ import annotations
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
from .. import register_skill, ParamDef
from .._base import _read_adata, _img_to_base64, _ensure_log1p, _gpu_init, _init_publication_style

@register_skill(
    name='foundation_model',
    description='Single-cell foundation models: scGPT, Geneformer, UCE, CellPLM. Generate cell embeddings or transfer annotations using pretrained deep learning models (GPU recommended).',
    params=[
        ParamDef(name='real_path', type='string', description='Path to the .h5ad file'),
        ParamDef(name='model', type='string', description='geneformer, scgpt, uce, cellplm (default: geneformer)', required=False),
    ],
)
def foundation_model(real_path: str, model: str = 'geneformer') -> dict:
    import omicverse as ov; _gpu_init()
    adata = _read_adata(real_path)
    try:
        ov.fm.embed(adata, model_name=model)
        s = f'{model} embeddings computed'
    except Exception as e:
        e = str(e)[:200]
        s = f'GPU recommended for {model}. Use geneformer for CPU. Error: {e}'
    adata.file.close()
    return {'model': model, 'status': s}


# ── Skill 18: custom_visualization ────────────────────────────
