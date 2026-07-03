"""Tool: web_search — delegates to Light literature-search scripts for literature mode."""
from __future__ import annotations
import json, subprocess, os, time
from .. import register_skill, ParamDef

_search_cache: dict = {}
_CACHE_TTL = 300

LIGHT_SCRIPT = os.path.expanduser('~/.claude/skills/light-literature-search/scripts/search_normalize.py')


def _search_light(query: str, n: int) -> dict:
    """Call Light literature-search's search_normalize.py."""
    try:
        result = subprocess.run(
            ['python3', LIGHT_SCRIPT, query, '--per-page', str(n), '--sort', 'relevance'],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'http_proxy': 'http://10.230.68.120:3128',
                 'https_proxy': 'http://10.230.68.120:3128'}
        )
        # Parse the markdown output to extract structured data
        # The script outputs a markdown table; we also get JSON-like structured data from SUMMARY line
        out = result.stdout
        lines = out.strip().split('\n')

        # Find the SUMMARY line for JSON-like data
        summary = {}
        for line in lines:
            if line.startswith('[SUMMARY]'):
                parts = line.replace('[SUMMARY] ', '').split()
                for p in parts:
                    if '=' in p:
                        k, v = p.split('=', 1)
                        summary[k] = v

        # Parse the markdown table
        results = []
        in_table = False
        headers = []
        for line in lines:
            if line.startswith('| # |'):
                in_table = True
                headers = [h.strip() for h in line.split('|')[1:-1]]
                continue
            if in_table and line.startswith('|---'):
                continue
            if in_table and line.startswith('| '):
                cells = [c.strip() for c in line.split('|')[1:-1]]
                if len(cells) >= 3:
                    entry = {'title': cells[1] if len(cells) > 1 else '',
                             'year': cells[2] if len(cells) > 2 else '',
                             'venue': cells[3] if len(cells) > 3 else '',
                             'citations': cells[4] if len(cells) > 4 else '',
                             'source': cells[5] if len(cells) > 5 else '',
                             'doi': cells[6] if len(cells) > 6 else ''}
                    results.append(entry)
            if in_table and not line.startswith('|'):
                in_table = False

        return {'query': query, 'source': f'Light-literature ({summary.get("raw", "?")} raw, {summary.get("merged", "?")} merged)',
                'results': results, 'n_results': len(results)}
    except Exception as e:
        return {'query': query, 'source': 'Light-literature', 'results': [], 'n_results': 0, 'error': str(e)}


@register_skill(
    name='web_search',
    description='Multi-source literature search using Light literature-search engine. '
                'Searches OpenAlex + Crossref + DOAJ + PubMed + arXiv automatically.',
    params=[
        ParamDef(name='query', type='string', description='Search query'),
        ParamDef(name='mode', type='string', description='literature (OpenAlex/Crossref/PubMed) or general',
                 enum=['literature', 'general'], required=False),
        ParamDef(name='max_results', type='integer', description='Max results (default: 10)', required=False),
    ],
)
def web_search(query: str, mode: str = 'literature', max_results: int = 10) -> dict:
    cache_key = (query.strip().lower(), mode)
    if cache_key in _search_cache:
        if time.time() - _search_cache[cache_key][1] < _CACHE_TTL:
            return _search_cache[cache_key][0]

    n = min(max_results, 20)
    if mode == 'general':
        result = {'query': query, 'mode': 'general', 'source': 'General web (unavailable)',
                  'results': [], 'n_results': 0}
    else:
        result = _search_light(query, n)

    _search_cache[cache_key] = (result, time.time())
    return result
