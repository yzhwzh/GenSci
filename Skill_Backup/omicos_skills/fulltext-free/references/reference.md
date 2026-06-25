# Quick commands: Full-text retrieval (free tier)

## The waterfall — try in order, stop at first hit

```python
import requests

EMAIL = "you@example.com"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"

def epmc_lookup(query):
    """query: 'DOI:10.x/y' | 'EXT_ID:<pmid> AND SRC:MED' | a PMCID"""
    r = requests.get(f"{EPMC}/search",
                     params={"query": query, "format": "json", "pageSize": 1})
    res = r.json()["resultList"]["result"]
    return res[0] if res else None

def epmc_fulltext_xml(pmcid):
    """Structured JATS XML for the OA subset. Empty string if not available."""
    r = requests.get(f"{EPMC}/PMC/{pmcid}/fullTextXML")
    return r.text if r.ok and r.text.strip().startswith("<") else ""

def unpaywall(doi, email=EMAIL):
    d = requests.get(f"https://api.unpaywall.org/v2/{doi}", params={"email": email}).json()
    if not d.get("is_oa"):
        return None
    loc = d.get("best_oa_location") or {}
    return {"url_pdf": loc.get("url_for_pdf"), "url": loc.get("url"),
            "version": loc.get("version"), "host": loc.get("host_type")}

def get_fulltext(doi):
    # 1. Europe PMC structured XML
    rec = epmc_lookup(f"DOI:{doi}")
    if rec and rec.get("pmcid"):
        xml = epmc_fulltext_xml(rec["pmcid"])
        if xml:
            return {"route": "europepmc_xml", "pmcid": rec["pmcid"], "content": xml}
    # 2. Unpaywall OA location
    oa = unpaywall(doi)
    if oa:
        return {"route": "unpaywall", "version": oa["version"],
                "url": oa["url_pdf"] or oa["url"]}
    # 3. honest paywall report
    return {"route": "paywalled", "doi": doi}
```

## Extract text from an OA PDF / HTML (after Unpaywall gives a URL)

```python
import io, requests
from pypdf import PdfReader
import trafilatura

def text_from_pdf_url(url):
    b = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=60).content
    reader = PdfReader(io.BytesIO(b))
    return "\n".join(p.extract_text() or "" for p in reader.pages)

def text_from_html_url(url):
    downloaded = trafilatura.fetch_url(url)
    return trafilatura.extract(downloaded)
```

## Identifier resolution

```python
# PMID → Europe PMC record
rec = epmc_lookup("EXT_ID:23945592 AND SRC:MED")

# PMCID → straight to full-text XML
xml = epmc_fulltext_xml("PMC4383356")

# bioRxiv DOI → preprint PDF
doi = "10.1101/2021.01.01.425318"
pdf = requests.get(f"https://www.biorxiv.org/content/{doi}.full.pdf",
                   headers={"User-Agent": "Mozilla/5.0"}).content

# arXiv ID → PDF
pdf = requests.get("https://arxiv.org/pdf/1706.03762.pdf").content
```

## Parse Europe PMC JATS XML

```python
from lxml import etree
root = etree.fromstring(xml.encode())
# JATS structure:
#   <article><body><sec><title>..</title><p>..</p></sec></body>
#   <fig>, <table-wrap>, <ref-list><ref>..
sections = [(s.findtext("title"), " ".join(s.itertext()))
            for s in root.iter("sec")]
```

## Unpaywall response — key fields

```text
is_oa                          bool — is there ANY free copy
best_oa_location.url_for_pdf    direct PDF link (may be null)
best_oa_location.url            landing page
best_oa_location.version        publishedVersion | acceptedVersion | submittedVersion
best_oa_location.host_type      publisher | repository
oa_locations[]                  all known OA copies, not just the best
```

## Troubleshooting

- Europe PMC `fullTextXML` returns HTML/empty → paper not in the OA full-text
  subset; fall through to Unpaywall.
- Unpaywall `is_oa: true` but `url_for_pdf` is null → only a landing page is
  known; fetch `url` and extract with `trafilatura`.
- Fetched "text" is short / looks like a challenge page → you hit a paywall or
  bot wall; do NOT scrape — report as paywalled.
- `accepted` vs `published` version → flag it; the accepted manuscript can
  differ from the version of record.
- Need to search *inside* full text, or text-mined gene/chemical annotations,
  or many papers at once → that's `fulltext-pro`, not this skill.
