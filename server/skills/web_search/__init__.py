"""Tool: web_search — search internet & literature via DuckDuckGo + EuropePMC."""
from __future__ import annotations
import json, urllib.request, urllib.parse
from .. import register_skill, ParamDef

PROXY = 'http://10.230.68.120:3128'


def _ddg(q: str, n: int) -> list:
    """General web search via DuckDuckGo."""
    try:
        from duckduckgo_search import DDGS
        with DDGS(proxy=PROXY) as ddgs:
            return [{'title': r['title'], 'snippet': r['body'][:300], 'url': r['href']}
                    for r in ddgs.text(q, max_results=n)]
    except:
        return []


def _pmc(q: str, n: int) -> list:
    """PubMed search via EuropePMC."""
    u = f'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={urllib.parse.quote(q)}&pageSize={n}&format=json'
    try:
        d = json.loads(urllib.request.urlopen(u, timeout=10).read())
        return [{'title': r.get('title',''), 'journal': r.get('journalTitle',''),
                 'year': (r.get('firstPublicationDate') or '')[:4],
                 'pmid': r.get('pmid',''), 'url': f"https://europepmc.org/article/med/{r.get('pmid','')}"}
                for r in d.get('resultList',{}).get('result',[])]
    except:
        return []


@register_skill(
    name='web_search',
    description='Search the internet (web pages, news, blogs, WeChat) or PubMed for literature. Use when you need to verify findings or look up current information.',
    params=[
        ParamDef(name='query', type='string', description='Search query (e.g. ACE2 expression in lung COPD)'),
        ParamDef(name='mode', type='string', description='general (web/WeChat/news) or literature (PubMed papers)',
                 enum=['general', 'literature'], required=False),
        ParamDef(name='max_results', type='integer', description='Max results (default: 5)', required=False),
    ],
)
def web_search(query: str, mode: str = 'general', max_results: int = 5) -> dict:
    if mode == 'literature':
        results = _pmc(query, max_results)
        source = 'EuropePMC'
    else:
        results = _ddg(query, max_results)
        source = 'DuckDuckGo'
    return {'query': query, 'mode': mode, 'source': source,
            'results': results, 'n_results': len(results)}
