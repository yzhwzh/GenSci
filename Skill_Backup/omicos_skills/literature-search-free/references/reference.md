# Quick commands: Literature search (free tier)

## PubMed — NCBI E-utilities

```python
import requests, time
EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EMAIL, TOOL = "you@example.com", "omicos"

def pubmed_search(term, retmax=25):
    r = requests.get(f"{EUTILS}/esearch.fcgi", params={
        "db": "pubmed", "term": term, "retmax": retmax,
        "retmode": "json", "email": EMAIL, "tool": TOOL})
    return r.json()["esearchresult"]["idlist"]

def pubmed_summary(pmids):
    r = requests.get(f"{EUTILS}/esummary.fcgi", params={
        "db": "pubmed", "id": ",".join(pmids), "retmode": "json",
        "email": EMAIL, "tool": TOOL})
    return r.json()["result"]

def pubmed_abstracts(pmids):
    r = requests.get(f"{EUTILS}/efetch.fcgi", params={
        "db": "pubmed", "id": ",".join(pmids), "rettype": "abstract",
        "retmode": "text", "email": EMAIL, "tool": TOOL})
    return r.text

pmids = pubmed_search('"CRISPR-Cas Systems"[MeSH] AND "Gene Editing"[MeSH]')
time.sleep(0.34)
meta = pubmed_summary(pmids)
```

## PubMed query patterns

```text
"Diabetes Mellitus"[MeSH] AND "Metformin"[MeSH]
"COVID-19"[Title/Abstract] AND "randomized controlled trial"[Publication Type]
(tumor OR tumour OR neoplasm) AND immunotherapy
"single cell RNA sequencing" AND methods
"Alzheimer Disease"[MeSH] AND pathophysiology AND review[Publication Type]
"CRISPR" AND ("2022"[Date - Publication]:"2024"[Date - Publication])
```

## bioRxiv / medRxiv

```python
import requests
BASE = "https://api.biorxiv.org"

# date range (cursor steps of 100)
data = requests.get(f"{BASE}/details/biorxiv/2024-01-01/2024-01-07/0").json()
total = data["messages"][0]["total"]

# by DOI — use [-1] for latest version
latest = requests.get(f"{BASE}/details/biorxiv/10.1101/2021.01.01.425318").json()["collection"][-1]

# published-version check
pub = requests.get(f"{BASE}/publisher/biorxiv/10.1101/2021.01.01.425318").json().get("collection", [])

# medRxiv: swap 'biorxiv' → 'medrxiv'
data_med = requests.get(f"{BASE}/details/medrxiv/2024-01-01/2024-01-07/0").json()
```

## Crossref

```python
import requests
MAILTO = "you@example.com"

# DOI → metadata
meta = requests.get("https://api.crossref.org/works/10.1038/nature12373",
                    params={"mailto": MAILTO}).json()["message"]

# keyword query
items = requests.get("https://api.crossref.org/works",
                     params={"query": "spatial transcriptomics", "rows": 10,
                             "mailto": MAILTO}).json()["message"]["items"]

# filter by date + type
items = requests.get("https://api.crossref.org/works",
                     params={"query": "scRNA-seq", "rows": 20, "mailto": MAILTO,
                             "filter": "from-pub-date:2023-01-01,type:journal-article"
                             }).json()["message"]["items"]
```

## Polite-pool / rate-limit cheatsheet

| API | Auth | Rate | Polite pool |
|---|---|---|---|
| PubMed E-utilities | none | 3 req/s | `email=` + `tool=` params |
| bioRxiv/medRxiv | none | no hard limit | `time.sleep(0.2)` between DOI lookups |
| Crossref | none | dynamic | `mailto=` param |

## Troubleshooting

- PubMed `esearch` returns nothing → check MeSH term spelling in the MeSH
  Browser; over-long ANDed queries match nothing — cut to 3–5 core terms.
- bioRxiv `collection` empty → DOI must start with `10.1101/`; verify date range.
- bioRxiv duplicate rows → dedup by DOI, `keep='last'` (versions).
- Crossref slow / 429 → always send `mailto`; add `time.sleep` for bulk.
- Need citation counts / citation graph / non-biomedical coverage → that's
  `literature-search-pro` (OpenAlex), not this skill.
