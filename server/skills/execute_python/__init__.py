"""Skill: execute_python — run Python code in OmicVerse environment."""
from __future__ import annotations
import sys, os, json, subprocess
from .. import register_skill, ParamDef

CONDA_PYTHON = '/data/yuanwuzhou/Software/Anaconda/envs/OmicVerse/bin/python3'


@register_skill(
    name='execute_python',
    description='Run Python analysis code in the OmicVerse environment. '
                'Use for complex multi-step analysis not covered by single tools '
                '(trajectory, enrichment, perturbation, GRN, etc.). '
                'The code has _rp (file path) and adata (loaded AnnData). Print JSON output.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to .h5ad file (auto-injected)'),
        ParamDef(name='code', type='string',
                 description='Python code. _rp = .h5ad path, adata = pre-loaded AnnData. Print JSON.'),
    ],
)
def execute_python(code: str, real_path: str = '') -> dict:
    rp = real_path or ''
    indented = '\n'.join('    ' + line for line in code.split('\n'))
    wrapped = (
        "import sys, json, numpy as np, pandas as pd, anndata\n"
        f"_rp = '{rp}'\n"
        "adata = anndata.read_h5ad(_rp) if _rp else None\n"
        "if adata is not None: adata._rp = _rp\n"
        "try:\n" + indented + "\n"
        "except Exception as e:\n"
        "    import traceback; print(json.dumps({'error': str(e), 'tb': traceback.format_exc()}))\n"
    )
    try:
        r = subprocess.run([CONDA_PYTHON, '-c', wrapped],
                           capture_output=True, text=True, timeout=300,
                           env={**os.environ, 'HDF5_USE_FILE_LOCKING': 'FALSE'})
        out, err = r.stdout.strip(), r.stderr.strip()
        result = {}
        if out:
            try: result = json.loads(out)
            except: result = {'output': out[:5000], 'stderr': err[:1000] if err else ''}
        elif err:
            result = {'error': err[:2000]}
        # Include the generated code for user review
        result['_generated_code'] = code.strip()[:2000]
        return result
    except subprocess.TimeoutExpired:
        return {'error': 'Timed out (>300s)'}
    except Exception as e:
        return {'error': str(e)}
