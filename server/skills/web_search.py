"""web_search — 基础搜索工具（不是 skill，只是可调用的函数）"""
import subprocess, json, os

LIGHT_SCRIPT = os.path.expanduser(
    '~/.claude/skills/light-literature-search/scripts/search_normalize.py')


def web_search(query: str, mode: str = 'literature', max_results: int = 10) -> dict:
    """Multi-source literature search via Light engine."""
    if mode != 'literature':
        return {'query': query, 'results': [], 'n_results': 0}
    n = min(max_results, 20)
    try:
        r = subprocess.run(
            ['python3', LIGHT_SCRIPT, query, '--per-page', str(n), '--sort', 'relevance'],
            capture_output=True, text=True, timeout=30,
            env={**os.environ, 'http_proxy': 'http://10.230.68.120:3128',
                 'https_proxy': 'http://10.230.68.120:3128'})
        results = []
        in_table = False
        for line in r.stdout.strip().split('\n'):
            if line.startswith('| # |'):
                in_table = True; continue
            if in_table and line.startswith('| '):
                cells = [c.strip() for c in line.split('|')[1:-1]]
                if len(cells) >= 3:
                    results.append({'title': cells[1], 'year': cells[2],
                                    'venue': cells[3], 'doi': cells[6] if len(cells) > 6 else ''})
            if in_table and not line.startswith('|'):
                in_table = False
        return {'query': query, 'results': results, 'n_results': len(results)}
    except Exception as e:
        return {'query': query, 'results': [], 'n_results': 0, 'error': str(e)}
