"""web_search — 通用网页搜索工具（基于 DuckDuckGo）"""
import warnings
warnings.filterwarnings('ignore')
from ddgs import DDGS

PROXY = 'http://10.230.68.120:3128'


def web_search(query: str, max_results: int = 10) -> dict:
    """Search the web using DuckDuckGo. Returns title, snippet, url."""
    n = min(max_results, 20)
    try:
        # Try with proxy first, fallback to direct
        try:
            with DDGS(proxy=PROXY) as ddgs:
                results = list(ddgs.text(query, max_results=n))
        except Exception:
            with DDGS() as ddgs:
                results = list(ddgs.text(query, max_results=n))
        return {'query': query, 'results': [
            {'title': r['title'], 'snippet': r['body'][:300], 'url': r['href']}
            for r in results
        ], 'n_results': len(results)}
    except Exception as e:
        return {'query': query, 'results': [], 'n_results': 0, 'error': str(e)}
