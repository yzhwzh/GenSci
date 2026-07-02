"""Tool: web_search — multi-source literature & web search (light-literature-search style).

Performance: uses parallel ThreadPoolExecutor for multi-source searches.
Single external API timeouts don't block the entire search.
"""
from __future__ import annotations
import json, urllib.request, urllib.parse, re, time
from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError as _FutureTimeout
from .. import register_skill, ParamDef

# Search cache: {(query, mode): (result, timestamp)}
_search_cache: dict = {}
_CACHE_TTL = 300  # 5 minutes

PROXY = 'http://10.230.68.120:3128'
# Per-request proxy handler (not global — avoids breaking localhost/Ollama calls)
import urllib.request as _ur
if PROXY:
    _proxy_support = urllib.request.ProxyHandler({'http': PROXY, 'https': PROXY})
    _proxy_opener = urllib.request.build_opener(_proxy_support)
else:
    _proxy_opener = urllib.request.build_opener()
_TIMEOUT = 5  # seconds per external API call (was 8)


def _fetch(url: str, timeout: int = _TIMEOUT, retries: int = 1) -> dict:
    attempt = 0
    while attempt <= retries:
        try:
            r = _proxy_opener.open(url, timeout=timeout)
            ct = r.headers.get('Content-Type', '')
            if ct.startswith('application/json') or 'json' in ct:
                return json.loads(r.read())
            return {}
        except Exception:
            attempt += 1
            if attempt <= retries:
                time.sleep(0.5)
    return {}


def _search_europepmc(q: str, n: int) -> list[dict]:
    url = f'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query={urllib.parse.quote(q)}&pageSize={n}&format=json'
    d = _fetch(url)
    results = []
    for r in d.get('resultList', {}).get('result', []):
        results.append({
            'title': r.get('title', ''),
            'authors': (r.get('authorString') or '')[:120],
            'journal': r.get('journalTitle', ''),
            'year': (r.get('firstPublicationDate') or '')[:4],
            'doi': r.get('doi', ''),
            'pmid': r.get('pmid', ''),
            'isOpenAccess': r.get('isOpenAccess', False),
            'citedBy': r.get('citedByCount', 0),
            'hasAbstract': bool(r.get('abstractText')),
            'url': f"https://europepmc.org/article/med/{r.get('pmid', '')}" if r.get('pmid') else '',
            'source': 'EuropePMC',
        })
    return results


def _search_crossref(q: str, n: int) -> list[dict]:
    url = f'https://api.crossref.org/works?query={urllib.parse.quote(q)}&rows={n}&sort=relevance&order=desc'
    d = _fetch(url)
    results = []
    for item in d.get('message', {}).get('items', []):
        doi = (item.get('DOI') or '')
        results.append({
            'title': (item.get('title') or [''])[0],
            'authors': ', '.join(a.get('family', '') for a in item.get('author', [])[:5]),
            'journal': (item.get('container-title') or [''])[0],
            'year': str((item.get('published-print') or item.get('published-online') or item.get('issued') or {}).get('date-parts', [['']])[0][0]) if item.get('published-print') or item.get('published-online') or item.get('issued') else '',
            'doi': doi,
            'isOpenAccess': item.get('is-referenced-by-count', 0) > 0,
            'citedBy': item.get('is-referenced-by-count', 0),
            'url': f'https://doi.org/{doi}' if doi else '',
            'source': 'Crossref',
        })
    return results


def _search_arxiv(q: str, n: int) -> list[dict]:
    import xml.etree.ElementTree as ET
    url = f'http://export.arxiv.org/api/query?search_query=all:{urllib.parse.quote(q)}&start=0&max_results={n}'
    try:
        r = _proxy_opener.open(url, timeout=_TIMEOUT)
        text = r.read().decode('utf-8')
        root = ET.fromstring(text)
        ns = {'a': 'http://www.w3.org/2005/Atom', 'arxiv': 'http://arxiv.org/schemas/atom'}
        results = []
        for entry in root.findall('a:entry', ns):
            title = (entry.find('a:title', ns).text or '').replace('\n', ' ').strip()
            aid = (entry.find('a:id', ns).text or '').split('/abs/')[-1] if entry.find('a:id', ns) else ''
            published = (entry.find('a:published', ns).text or '')[:4]
            summary = (entry.find('a:summary', ns).text or '').replace('\n', ' ').strip()[:300]
            authors = ', '.join(a.find('a:name', ns).text or '' for a in entry.findall('a:author', ns)[:5])
            results.append({
                'title': title, 'authors': authors, 'year': published,
                'source': 'arXiv', 'url': f'https://arxiv.org/abs/{aid}',
                'hasAbstract': bool(summary), 'arxiv_id': aid,
            })
        return results
    except Exception:
        return []


def _search_ddg(q: str, n: int) -> list[dict]:
    try:
        from duckduckgo_search import DDGS
        with DDGS(proxy=PROXY) as ddgs:
            return [{'title': r['title'], 'snippet': r['body'][:400], 'url': r['href'], 'source': 'DuckDuckGo'}
                    for r in ddgs.text(q, max_results=n)]
    except Exception:
        return []


def _dedup(results: list[dict]) -> list[dict]:
    seen = set(); deduped = []
    for r in results:
        key = r.get('doi', '') or r.get('title', '')[:50]
        if key and key not in seen:
            seen.add(key); deduped.append(r)
    return deduped


@register_skill(
    name='web_search',
    description='Multi-source search: literature (PubMed/Crossref/arXiv) or general web. '
                'Automatically searches multiple sources, deduplicates, and returns structured results with metadata.',
    params=[
        ParamDef(name='query', type='string', description='Search query (e.g. ACE2 expression in lung COPD)'),
        ParamDef(name='mode', type='string', description='literature (PubMed+Crossref+arXiv) or general (web)',
                 enum=['literature', 'general'], required=False),
        ParamDef(name='max_results', type='integer', description='Max results per source (default: 5)', required=False),
    ],
)
def web_search(query: str, mode: str = 'literature', max_results: int = 5) -> dict:
    import time as _time

    # Check cache
    cache_key = (query.strip().lower(), mode)
    if cache_key in _search_cache:
        cached = _search_cache[cache_key]
        if _time.time() - cached[1] < _CACHE_TTL:
            return cached[0]

    n = min(max_results, 10)
    if mode == 'general':
        all_results = _search_ddg(query, n)
        source_desc = 'DuckDuckGo'
    else:
        # PARALLEL search across 3 sources — biggest perf win
        # Each source has an independent timeout; one slow source won't block others
        sources = [
            ('EuropePMC', _search_europepmc, (query, n)),
            ('Crossref', _search_crossref, (query, n)),
            ('arXiv', _search_arxiv, (query, n)),
        ]
        all_results = []
        start = time.time()
        with ThreadPoolExecutor(max_workers=3) as pool:
            futures = {pool.submit(fn, *args): name for name, fn, args in sources}
            try:
                for future in as_completed(futures, timeout=_TIMEOUT + 1):
                    name = futures[future]
                    try:
                        result = future.result()
                        all_results.extend(result)
                    except Exception:
                        pass
            except _FutureTimeout:
                remaining = sum(1 for f in futures if not f.done())
                if remaining:
                    print(f'[web_search] {remaining} source(s) timed out')
        elapsed = time.time() - start
        all_results = _dedup(all_results)
        source_desc = f'EuropePMC+Crossref+arXiv ({elapsed:.1f}s)'
    result = {'query': query, 'mode': mode, 'source': source_desc,
              'results': all_results[:n * 3], 'n_results': len(all_results)}
    # Cache result
    _search_cache[cache_key] = (result, _time.time())
    if len(_search_cache) > 100:
        # Evict oldest
        oldest = min(_search_cache.keys(), key=lambda k: _search_cache[k][1])
        _search_cache.pop(oldest, None)
    return result
