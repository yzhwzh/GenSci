# Quick commands: Literature search (pro tier)

> Query construction (PICO / MeSH / boolean) lives in `literature-search-free`.
> This file is the OpenAlex + Semantic Scholar layer only.

## OpenAlex — broad search

```python
import requests
BASE, MAILTO = "https://api.openalex.org", "you@example.com"

# keyword search with filters
data = requests.get(f"{BASE}/works", params={
    "search": "single-cell RNA sequencing",
    "filter": "publication_year:2020-2024,open_access.is_oa:true",
    "per_page": 25, "mailto": MAILTO,
    "select": "id,doi,title,publication_year,cited_by_count,open_access"}).json()

# by DOI
work = requests.get(f"{BASE}/works/https://doi.org/10.1038/s41592-019-0458-z",
                    params={"mailto": MAILTO}).json()

# cursor pagination (deep traversal)
cursor, out = "*", []
while len(out) < 500:
    d = requests.get(f"{BASE}/works", params={
        "search": "drug repurposing", "per_page": 200, "cursor": cursor,
        "mailto": MAILTO, "select": "id,doi,title,cited_by_count"}).json()
    out += d["results"]; cursor = d["meta"].get("next_cursor")
    if not cursor: break
```

## OpenAlex — citation graph

```python
work_id = "W2018426904"
# backward: references
refs = requests.get(f"{BASE}/works/{work_id}",
    params={"select": "referenced_works,title", "mailto": MAILTO}).json()["referenced_works"]
# forward: citing works
citing = requests.get(f"{BASE}/works",
    params={"filter": f"cites:{work_id}", "per_page": 50, "mailto": MAILTO}).json()["results"]
# batch-fetch metadata for a set of OpenAlex IDs
ids = "|".join(i.split("/")[-1] for i in refs[:50])
meta = requests.get(f"{BASE}/works",
    params={"filter": f"openalex_id:{ids}", "per_page": 50, "mailto": MAILTO}).json()["results"]
```

## OpenAlex — abstract reconstruction

```python
inv = work.get("abstract_inverted_index")
if inv:
    pos = {p: w for w, ps in inv.items() for p in ps}
    abstract = " ".join(pos[i] for i in sorted(pos))
```

## OpenAlex — authors, concepts, venues

```python
# author + ORCID
authors = requests.get(f"{BASE}/authors",
    params={"search": "Jennifer Doudna", "mailto": MAILTO}).json()["results"]
papers = requests.get(f"{BASE}/works",
    params={"filter": "author.orcid:0000-0001-8742-3594",
            "sort": "cited_by_count:desc", "mailto": MAILTO}).json()["results"]
# concept trend by year
trend = requests.get(f"{BASE}/works",
    params={"filter": "concepts.id:C154945302,publication_year:2015-2024",
            "group_by": "publication_year", "mailto": MAILTO}).json()["group_by"]
# journal by ISSN
nature = requests.get(f"{BASE}/works",
    params={"filter": "primary_location.source.issn:0028-0836,publication_year:2023",
            "sort": "cited_by_count:desc", "mailto": MAILTO}).json()["results"]
```

## Semantic Scholar — AI-layer search

```python
import requests
S2 = "https://api.semanticscholar.org/graph/v1"
HEADERS = {}  # {"x-api-key": "<free key>"} — request at api.semanticscholar.org

# relevance search with AI fields
res = requests.get(f"{S2}/paper/search", headers=HEADERS, params={
    "query": "spatial transcriptomics deconvolution", "limit": 20,
    "fields": "title,year,abstract,tldr,citationCount,"
              "influentialCitationCount,openAccessPdf,externalIds"}).json()

# single paper (ID can be DOI:..., PMID:..., arXiv:..., or S2 hash)
paper = requests.get(f"{S2}/paper/DOI:10.1038/nature12373", headers=HEADERS,
    params={"fields": "title,tldr,influentialCitationCount,references,citations"}).json()

# citation contexts + intents (used-as-method vs mentioned)
cites = requests.get(f"{S2}/paper/{paper_id}/citations", headers=HEADERS,
    params={"fields": "contexts,intents,title,year", "limit": 100}).json()

# batch resolve up to 500 IDs
batch = requests.post(f"{S2}/paper/batch", headers=HEADERS,
    params={"fields": "title,year,tldr,influentialCitationCount"},
    json={"ids": ["DOI:10.1038/nature12373", "PMID:23945592", "arXiv:1706.03762"]}).json()
```

## Snowball discovery loop

```python
seen, frontier = set(), [seed_work_id]
for _ in range(3):                       # 3 hops
    next_frontier = []
    for wid in frontier:
        if wid in seen: continue
        seen.add(wid)
        w = requests.get(f"{BASE}/works/{wid}",
            params={"select": "referenced_works", "mailto": MAILTO}).json()
        cites = requests.get(f"{BASE}/works",
            params={"filter": f"cites:{wid}", "per_page": 25, "mailto": MAILTO}
            ).json()["results"]
        next_frontier += [i.split("/")[-1] for i in w.get("referenced_works", [])]
        next_frontier += [c["id"].split("/")[-1] for c in cites]
    frontier = next_frontier
```

## Rate-limit cheatsheet

| API | Auth | Rate | Notes |
|---|---|---|---|
| OpenAlex | none | 10 req/s | always send `mailto`; cursor (not offset) past 10k |
| Semantic Scholar | optional free key | ~100 req/5min anon; higher with key | `x-api-key` header; back off on 429; use `/paper/batch` |

## Troubleshooting

- OpenAlex 429 → send `mailto`, add `time.sleep(0.15)`.
- OpenAlex cursor returns duplicates → cursor expired; restart with `cursor="*"`.
- OpenAlex DOI 404 → not indexed; fall back to title search.
- S2 `total: null` / empty `data` → anonymous rate limit hit; request a free
  key, or back off and retry; use `/paper/batch` to cut request count.
- S2 `tldr` is `None` → not all papers have one; don't assume it's present.
