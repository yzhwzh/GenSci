"""Skill: execute_python — run Python code in OmicVerse environment."""
from __future__ import annotations
import sys, os, json, subprocess
from .. import register_skill, ParamDef

CONDA_PYTHON = '/data/yuanwuzhou/Software/Anaconda/envs/OmicVerse/bin/python3'


@register_skill(
    name='execute_python',
    description='Run Python code in OmicVerse. _rp + adata pre-loaded. '
                'For complex analysis not covered by single tools. '
                'Plan the code carefully — avoid trial-and-error. '
                'Timeout: 120s.',
    params=[
        ParamDef(name='real_path', type='string', description='Path to .h5ad file (auto-injected)'),
        ParamDef(name='code', type='string',
                 description='Python code. _rp = AnnData (pre-loaded), adata = AnnData, _rp_path = .h5ad path. Print JSON.'),
    ],
)
def execute_python(code: str, real_path: str = '') -> dict:
    rp = real_path or ''
    indented = '\n'.join('    ' + line for line in code.split('\n'))
    wrapped = (
        "import sys, json, numpy as np, pandas as pd, anndata\n"
        f"_rp_path = '{rp}'\n"
        "adata = anndata.read_h5ad(_rp_path) if _rp_path else None\n"
        "# _rp is set to the AnnData object (for LLM code convention)\n"
        "_rp = adata\n"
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
