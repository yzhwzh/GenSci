"""Tool: web_search — search literature & web via free APIs."""
from __future__ import annotations
import json, urllib.request, urllib.parse
from .. import register_skill, ParamDef


def _pmc(q: str, n: int) -> list:
    u = f'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={urllib.parse.quote(q)}&pageSize={n}&format=json'
    try:
        d = json.loads(urllib.request.urlopen(u, timeout=10).read())
        return [{'title': r.get('title',''), 'journal': r.get('journalTitle',''),
                 'year': (r.get('firstPublicationDate') or '')[:4], 'pmid': r.get('pmid',''),
                 'url': f"https://europepmc.org/article/med/{r.get('pmid','')}"} for r in d.get('resultList',{}).get('result',[])]
    except: return []


def _wiki(q: str, n: int) -> list:
    u = f'https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch={urllib.parse.quote(q)}&format=json&srlimit={n}'
    try:
        d = json.loads(urllib.request.urlopen(u, timeout=10).read())
        return [{'title': r.get('title',''), 'snippet': r.get('snippet','').replace('<span class=\"searchmatch\">','').replace('</span>','')[:300],
                 'url': f"https://en.wikipedia.org/wiki/{urllib.parse.quote(r.get('title',''))}"} for r in d.get('query',{}).get('search',[])]
    except: return []


@register_skill(
    name='web_search',
    description='Search the web for literature or gene information. Use when you need to verify findings against published research.',
    params=[
        ParamDef(name='query', type='string', description='Search query (e.g. ACE2 expression in lung COPD)'),
        ParamDef(name='mode', type='string', description='literature (PubMed) or general (Wikipedia)', enum=['literature', 'general'], required=False),
        ParamDef(name='max_results', type='integer', description='Max results (default: 5)', required=False),
    ],
)
def web_search(query: str, mode: str = 'literature', max_results: int = 5) -> dict:
    results = _pmc(query, max_results) if mode == 'literature' else _wiki(query, max_results)
    return {'query': query, 'mode': mode, 'source': 'EuropePMC' if mode == 'literature' else 'Wikipedia',
            'results': results, 'n_results': len(results)}
