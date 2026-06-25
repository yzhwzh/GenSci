# Retraction Check — copy/paste snippets

## Setup

```python
import requests, time
from typing import Iterable

CROSSREF = "https://api.crossref.org/works"
LABS_DATA = "https://api.labs.crossref.org/data/retractionwatch"
MAILTO = "you@example.com"
HEADERS = {"User-Agent": f"omicos-clinical-translator/1.0 (mailto:{MAILTO})"}
```

## Single-DOI check (online)

```python
def check_doi(doi):
    r = requests.get(f"{CROSSREF}/{doi}", params={"mailto": MAILTO},
                     headers=HEADERS, timeout=20)
    if r.status_code == 404:
        return {"doi": doi, "found": False}
    msg = r.json()["message"]
    updates = msg.get("update-to", [])
    types = [u["type"] for u in updates]
    return {
        "doi": doi,
        "found": True,
        "title": (msg.get("title") or [""])[0],
        "is_retracted": "retraction" in types,
        "has_eoc": "expression_of_concern" in types,
        "is_corrected": "correction" in types,
        "updates": updates,
    }
```

## Classify a citation list (online, small N)

```python
def classify(dois, pace=0.1):
    cats = {"retracted": [], "eoc": [], "corrected": [], "clean": [], "notfound": []}
    for d in dois:
        r = check_doi(d)
        if not r.get("found"):
            cats["notfound"].append(r)
        elif r["is_retracted"]:
            cats["retracted"].append(r)
        elif r["has_eoc"]:
            cats["eoc"].append(r)
        elif r["is_corrected"]:
            cats["corrected"].append(r)
        else:
            cats["clean"].append(r)
        time.sleep(pace)
    return cats

cats = classify(["10.1038/nature12345", "10.2147/CMAR.S324920"])
```

## Bulk dataset load (offline, recommended for N>50)

```python
import csv, io

def load_retraction_watch():
    r = requests.get(LABS_DATA, params={"mailto": MAILTO},
                     headers=HEADERS, timeout=120)
    r.raise_for_status()
    reader = csv.DictReader(io.StringIO(r.text))
    by_doi = {}
    for row in reader:
        orig = (row.get("OriginalPaperDOI") or "").strip().lower()
        if orig:
            by_doi.setdefault(orig, []).append(row)
    return by_doi

rw = load_retraction_watch()
```

## Offline classify (after loading the CSV)

```python
def offline_classify(rw, dois):
    cats = {"retracted": [], "eoc": [], "corrected": [], "clean": []}
    for d in dois:
        rows = rw.get(d.lower(), [])
        if not rows:
            cats["clean"].append({"doi": d})
            continue
        natures = {r["RetractionNature"] for r in rows}
        if "Retraction" in natures:
            cats["retracted"].append({"doi": d, "rows": rows})
        elif "Expression of concern" in natures:
            cats["eoc"].append({"doi": d, "rows": rows})
        elif "Correction" in natures:
            cats["corrected"].append({"doi": d, "rows": rows})
        else:
            cats["clean"].append({"doi": d})
    return cats
```

## PMID → DOI bridge

```python
def pmid_to_doi(pmid):
    r = requests.get("https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/",
                     params={"ids": pmid, "format": "json",
                             "tool": "omicos", "email": MAILTO},
                     timeout=20).json()
    rec = r.get("records", [{}])[0]
    return rec.get("doi")
```

## Markdown report

```python
def format_report(cats):
    lines = ["## Retraction check"]
    for label, key in [("RETRACTED — exclude", "retracted"),
                       ("EXPRESSION OF CONCERN — flag", "eoc"),
                       ("CORRECTED — note", "corrected")]:
        items = cats.get(key, [])
        lines.append(f"\n### {label} ({len(items)})")
        for r in items:
            title = r.get("title") or (r.get("rows", [{}])[0].get("Title") or "")
            lines.append(f"- `{r['doi']}` — {title[:100]}")
    clean = cats.get("clean", [])
    lines.append(f"\n### CLEAN — include ({len(clean)})")
    return "\n".join(lines)

print(format_report(cats))
```
