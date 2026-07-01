"""Skill: gene_info — query gene function via MyGene.info API."""
from __future__ import annotations
import json, urllib.request
from .. import register_skill, ParamDef


@register_skill(
    name='gene_info',
    description='Look up gene function, summary, pathways from public databases. Use when user asks what a gene does.',
    params=[
        ParamDef(name='genes', type='string', description='Comma-separated gene symbols (e.g. ACE2,TMPRSS2)'),
        ParamDef(name='species', type='string', description='human or mouse (default: human)', required=False),
    ],
)
def gene_info(genes: str, species: str = 'human') -> dict:
    url = f'https://mygene.info/v3/query?q={genes}&fields=symbol,name,summary,pathways,uniprot&species={species}'
    try:
        resp = urllib.request.urlopen(url, timeout=10)
        data = json.loads(resp.read())
    except Exception as e:
        return {'error': f'Query failed: {e}'}
    results = []
    for hit in data.get('hits', []):
        entry = {'gene': hit.get('symbol', ''), 'name': hit.get('name', ''),
                 'summary': (hit.get('summary') or '')[:500]}
        pw = hit.get('pathways', {})
        if pw:
            ps = set()
            for src in pw.values():
                if isinstance(src, list):
                    for p in src:
                        if isinstance(p, dict) and p.get('name'): ps.add(p['name'])
            if ps: entry['pathways'] = list(ps)[:10]
        results.append(entry)
    return {'query': genes, 'species': species, 'results': results, 'source': 'MyGene.info'}
