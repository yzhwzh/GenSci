# Quick commands: Full-text mining (pro tier)

> Single-paper retrieval lives in `fulltext-free`. This file is the
> corpus-level layer: Europe PMC full-text search + annotations + CORE.

## Europe PMC — search within full text

```python
import requests
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"

# match terms in the BODY, not just abstract
r = requests.get(f"{EPMC}/search", params={
    "query": 'FULL_TEXT:"STAGATE" AND FULL_TEXT:"spatial domain" AND OPEN_ACCESS:y',
    "format": "json", "pageSize": 100, "resultType": "core"})
hits = r.json()["resultList"]["result"]

# section-scoped fields
#   METHODS:"..."  RESULTS:"..."  ABSTRACT:"..."  TITLE:"..."
#   AUTH:"..."  PUB_YEAR:2023  OPEN_ACCESS:y  HAS_DATA:y

# cursorMark pagination
cursor, out = "*", []
while True:
    d = requests.get(f"{EPMC}/search", params={
        "query": 'FULL_TEXT:"cell2location" AND OPEN_ACCESS:y',
        "format": "json", "pageSize": 1000, "cursorMark": cursor}).json()
    out += d["resultList"]["result"]
    nxt = d.get("nextCursorMark")
    if not nxt or nxt == cursor:
        break
    cursor = nxt
```

## Europe PMC — text-mined annotations

```python
ANNOT = "https://www.ebi.ac.uk/europepmc/annotations_api"

# annotations for one or more articles
r = requests.get(f"{ANNOT}/annotationsByArticleIds", params={
    "articleIds": "MED:23945592,PMC:PMC4383356",
    "type": "Gene_Proteins",          # Chemicals | Diseases | Organisms |
                                      # Accession Numbers | ...
    "format": "JSON"})
for art in r.json():
    for ann in art.get("annotations", []):
        print(ann["type"], ann["exact"], ann.get("tags"))

# all entity types at once: omit `type`
```

## CORE — aggregated OA full text

```python
CORE = "https://api.core.ac.uk/v3"
HEADERS = {"Authorization": "Bearer <CORE_API_KEY>"}   # free key: core.ac.uk/services/api

# full-text search
r = requests.get(f"{CORE}/search/works", headers=HEADERS, params={
    "q": 'fullText:"single-cell" AND fullText:"spatial transcriptomics"',
    "limit": 50})
for w in r.json().get("results", []):
    has_text = bool(w.get("fullText"))
    print(w.get("doi"), w.get("title","")[:55], "fulltext:", has_text)

# single work by ID — fullText often inline (no PDF parsing needed)
work = requests.get(f"{CORE}/works/<core_id>", headers=HEADERS).json()
text = work.get("fullText")
```

## Corpus mining loop

```python
# 1. scope corpus via Europe PMC full-text search (OA subset)
corpus = []
cursor = "*"
while len(corpus) < 500:
    d = requests.get(f"{EPMC}/search", params={
        "query": 'FULL_TEXT:"STAGATE" AND OPEN_ACCESS:y',
        "format": "json", "pageSize": 1000, "cursorMark": cursor}).json()
    corpus += d["resultList"]["result"]
    nxt = d.get("nextCursorMark")
    if not nxt or nxt == cursor: break
    cursor = nxt

# 2. pull full text per hit (Europe PMC fullTextXML — see fulltext-free)
for paper in corpus:
    if paper.get("pmcid"):
        xml = requests.get(f"{EPMC}/PMC/{paper['pmcid']}/fullTextXML").text

# 3. pull entity annotations per hit
ids = ",".join(f"MED:{p['id']}" for p in corpus if p["source"] == "MED")
annos = requests.get(f"{ANNOT}/annotationsByArticleIds",
    params={"articleIds": ids[:2000], "type": "Gene_Proteins", "format": "JSON"}).json()
```

## Europe PMC query fields cheatsheet

| Field | Matches |
|---|---|
| `FULL_TEXT:"..."` | anywhere in the body text |
| `METHODS:"..."` / `RESULTS:"..."` | within that section |
| `ABSTRACT:"..."` / `TITLE:"..."` | abstract / title only |
| `AUTH:"Surname I"` | author |
| `PUB_YEAR:2020-2024` | publication year range |
| `OPEN_ACCESS:y` | OA full-text subset (retrievable) |
| `HAS_DATA:y` | linked datasets present |

## Troubleshooting

- Full-text search returns hits you can't fetch → add `OPEN_ACCESS:y`; without
  it you get matches outside the retrievable OA subset.
- `cursorMark` loops forever → stop when `nextCursorMark == cursorMark`.
- CORE 401 → missing/invalid API key; register free at core.ac.uk/services/api.
- CORE result has no `fullText` → that work's text wasn't extracted; fall back
  to Europe PMC `fullTextXML` or `fulltext-free`'s waterfall.
- Annotations list empty → wrong `type` value, or the article wasn't
  text-mined; omit `type` to see everything available.
- Just need ONE paper's text → use `fulltext-free`, not this skill.
