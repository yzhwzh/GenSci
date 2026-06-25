# Gene Lookup — copy/paste snippets

## Setup

```python
import requests

BASE = "https://mygene.info/v3"
HEADERS = {"User-Agent": "omicos-clinical-translator/1.0"}
DEFAULT_FIELDS = (
    "symbol,name,HGNC,entrezgene,uniprot.Swiss-Prot,ensembl.gene,"
    "alias,summary,genomic_pos,go.BP,pathway.reactome"
)
```

## Resolve a single symbol → canonical record

```python
def resolve(symbol):
    r = requests.get(f"{BASE}/query", params={
        "q": symbol, "species": "human", "size": 1,
        "fields": DEFAULT_FIELDS,
    }, headers=HEADERS, timeout=20)
    r.raise_for_status()
    hits = r.json().get("hits", [])
    return hits[0] if hits else None

g = resolve("KRAS")
```

## Batch lookup for a DEG list

```python
def batch(symbols, fields=DEFAULT_FIELDS):
    r = requests.post(f"{BASE}/query", data={
        "q": ",".join(symbols),
        "scopes": "symbol,alias",
        "species": "human",
        "fields": fields,
    }, headers=HEADERS, timeout=30)
    r.raise_for_status()
    out = {}
    for entry in r.json():
        if entry.get("notfound"):
            out[entry["query"]] = None
        else:
            out[entry["query"]] = entry
    return out

deg = ["KRAS", "TP53", "EGFR", "MADE_UP_GENE", "BRAF"]
hits = batch(deg)
missing = [s for s, v in hits.items() if v is None]
print(f"{len(deg) - len(missing)}/{len(deg)} resolved; missing: {missing}")
```

## ID conversion — Ensembl ID → symbol + UniProt

```python
def by_ensembl(ensembl_id):
    r = requests.get(f"{BASE}/query", params={
        "q": ensembl_id, "scopes": "ensembl.gene",
        "species": "human",
        "fields": "symbol,HGNC,uniprot.Swiss-Prot,name",
        "size": 1,
    }, headers=HEADERS, timeout=20).json()
    return r["hits"][0] if r["hits"] else None

x = by_ensembl("ENSG00000133703")  # → KRAS
```

## UniProt → gene symbol

```python
r = requests.get(f"{BASE}/query", params={
    "q": "P01116", "scopes": "uniprot.Swiss-Prot",
    "species": "human", "fields": "symbol,HGNC,name", "size": 1,
}, headers=HEADERS, timeout=20).json()
```

## Pull ClinVar variants for a gene

```python
def clinvar_variants(symbol, top=10):
    r = requests.get(f"{BASE}/query", params={
        "q": symbol, "species": "human",
        "fields": "symbol,clinvar.variant", "size": 1,
    }, headers=HEADERS, timeout=20).json()
    hit = r["hits"][0]
    variants = hit.get("clinvar", {}).get("variant", [])
    # filter pathogenic
    patho = [v for v in variants
             if "athogenic" in v.get("clinical_significance", "")]
    return patho[:top]

print(clinvar_variants("BRCA1", top=5))
```

## Format the gene card (agent output)

```python
def gene_card(hit):
    sym = hit["symbol"]
    hgnc = hit.get("HGNC", "?")
    entrez = hit.get("entrezgene", "?")
    uniprot = hit.get("uniprot", {}).get("Swiss-Prot", "?")
    aliases = ", ".join(hit.get("alias", [])[:5]) or "—"
    pos = hit.get("genomic_pos", {})
    loc = (f"chr{pos.get('chr')}:{pos.get('start')}-{pos.get('end')}"
           if pos else "?")
    summary = (hit.get("summary") or "")[:400]
    return (
        f"**{sym}** (HGNC:{hgnc}, NCBI Gene:{entrez}, UniProt:{uniprot})\n"
        f"- Aliases: {aliases}\n"
        f"- Location: {loc}\n"
        f"- Summary: {summary}\n"
    )

print(gene_card(g))
```

## Robust resolution chain (handles synonyms)

```python
def robust_resolve(query):
    # try symbol first, fall back to alias, then any scope
    for scope in ("symbol", "alias", "entrezgene,ensembl.gene,uniprot.Swiss-Prot"):
        r = requests.get(f"{BASE}/query", params={
            "q": query, "scopes": scope, "species": "human",
            "fields": DEFAULT_FIELDS, "size": 1,
        }, headers=HEADERS, timeout=20).json()
        if r["hits"]:
            return r["hits"][0], scope
    return None, None

hit, matched_via = robust_resolve("p53")  # → TP53 via alias
```
