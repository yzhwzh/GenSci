# Pathway Clinical Landscape — copy/paste snippets

## Setup

```python
import requests, time
from collections import Counter

RX = "https://reactome.org/ContentService"
OT = "https://api.platform.opentargets.org/api/v4/graphql"
CT = "https://clinicaltrials.gov/api/v2/studies"
H = {"Accept": "application/json",
     "User-Agent": "omicos-clinical-translator/1.0"}
```

## Search → top pathway hit

```python
def find_pathway(term, species="Homo sapiens"):
    r = requests.get(f"{RX}/search/query",
                     params={"query": term, "species": species,
                             "types": "Pathway"},
                     headers=H, timeout=30).json()
    for group in r.get("results", []):
        if group["typeName"].lower() == "pathway":
            return group["entries"]
    return []

p = find_pathway("MAPK signaling")[0]
print(p["stId"], p["name"])
```

## Pathway → gene symbols

```python
def pathway_genes(stable_id):
    r = requests.get(f"{RX}/data/participants/{stable_id}",
                     headers=H, timeout=30).json()
    symbols, uniprots = set(), set()
    for part in r:
        for ref in part.get("refEntities", []):
            if ref.get("schemaClass") == "ReferenceGeneProduct":
                if ref.get("identifier"):
                    uniprots.add(ref["identifier"])
                for n in ref.get("geneName", []):
                    symbols.add(n)
    return sorted(symbols), sorted(uniprots)

symbols, uniprots = pathway_genes("R-HSA-5683057")
```

## Reverse: gene → pathways

```python
def pathways_for(symbol):
    r = requests.get(f"{RX}/data/pathways/low/entity/{symbol}",
                     params={"species": "Homo sapiens"},
                     headers=H, timeout=30).json()
    return [(p["stId"], p["displayName"]) for p in r]
```

## Open Targets fan-out

```python
SEARCH_Q = """
query Search($q: String!) {
  search(queryString: $q, entityNames: ["target"]) {
    hits { id entity }
  }
}
"""

TARGET_Q = """
query T($ensg: String!) {
  target(ensemblId: $ensg) {
    approvedSymbol
    tractability { modality label value }
    knownDrugs(size: 50) {
      count
      rows {
        drug { name drugType isApproved maximumClinicalTrialPhase }
        phase status mechanismOfAction
        disease { id name }
      }
    }
  }
}
"""

def gql(q, v):
    r = requests.post(OT, json={"query": q, "variables": v}, timeout=45)
    r.raise_for_status()
    return r.json()["data"]

def ensembl_for(sym):
    hits = gql(SEARCH_Q, {"q": sym})["search"]["hits"]
    return hits[0]["id"] if hits else None

def target_info(sym):
    ensg = ensembl_for(sym)
    if not ensg:
        return None
    return gql(TARGET_Q, {"ensg": ensg})["target"]
```

## Pathway-level druggability table

```python
def landscape(stable_id, max_genes=40, pace=0.05):
    symbols, _ = pathway_genes(stable_id)
    rows = []
    for sym in symbols[:max_genes]:
        try:
            t = target_info(sym)
        except Exception:
            t = None
        if not t:
            continue
        sm_buckets = [tr["label"] for tr in t["tractability"]
                      if tr["value"] and tr["modality"] == "Small molecule"]
        rows.append({
            "symbol": t["approvedSymbol"],
            "top_sm_bucket": sm_buckets[0] if sm_buckets else None,
            "n_drugs": t["knownDrugs"]["count"],
            "n_approved": sum(1 for r in t["knownDrugs"]["rows"]
                              if r["drug"].get("isApproved")),
            "drugs": [r["drug"]["name"] for r in t["knownDrugs"]["rows"][:3]],
        })
        time.sleep(pace)
    return rows

rows = landscape("R-HSA-5683057", max_genes=30)
```

## Coverage summary

```python
def coverage(rows):
    n = len(rows)
    approved = sum(1 for r in rows if r["n_approved"] > 0)
    any_drug = sum(1 for r in rows if r["n_drugs"] > 0)
    undeveloped_but_druggable = sum(
        1 for r in rows
        if r["n_drugs"] == 0
        and (r["top_sm_bucket"] or "").startswith("Druggable Family"))
    return {
        "members_with_data": n,
        "≥1 approved drug":   f"{approved}/{n} ({100*approved/n:.0f}%)" if n else "—",
        "≥1 clinical candidate": f"{any_drug}/{n} ({100*any_drug/n:.0f}%)" if n else "—",
        "druggable but untouched": undeveloped_but_druggable,
    }

print(coverage(rows))
```

## Aggregate trial coverage

```python
def pathway_trials(symbols, batch=20, phases=("PHASE2", "PHASE3"),
                   statuses=("RECRUITING", "ACTIVE_NOT_RECRUITING")):
    seen = {}  # NCT -> study
    for i in range(0, len(symbols), batch):
        chunk = symbols[i:i+batch]
        term = " OR ".join(chunk)
        r = requests.get(CT, params={
            "query.term": term,
            "filter.overallStatus": "|".join(statuses),
            "filter.phase": "|".join(phases),
            "pageSize": 500, "format": "json",
        }, timeout=45).json()
        for s in r.get("studies", []):
            nct = s["protocolSection"]["identificationModule"]["nctId"]
            seen[nct] = s
        time.sleep(0.1)
    return seen

trials = pathway_trials(symbols[:30])
print(f"{len(trials)} unique active P2/P3 trials touch pathway members")
```

## Trial → which pathway member is named

```python
def trial_member_match(study, symbols):
    """Crude: match the study brief title against pathway symbols."""
    text = (
        study["protocolSection"]["identificationModule"].get("briefTitle", "")
        + " " + study["protocolSection"].get("conditionsModule", {})
                     .get("keywords", [""])[0]
    ).upper()
    return [s for s in symbols if s.upper() in text]

# Tally which symbols are most-represented across trials
tally = Counter()
for nct, s in trials.items():
    for sym in trial_member_match(s, symbols):
        tally[sym] += 1

print(tally.most_common(10))
```

## Markdown report

```python
def format_landscape(name, stable_id, rows, cov, trial_count):
    lines = [
        f"## Pathway clinical landscape: {name} ({stable_id})",
        f"**Members analysed:** {len(rows)}",
        "",
        "### Druggability snapshot",
        "| Symbol | Top SM bucket | # drugs | # approved | Example |",
        "|---|---|---|---|---|",
    ]
    for r in sorted(rows, key=lambda x: x["n_approved"], reverse=True):
        ex = ", ".join(r["drugs"][:3]) or "—"
        lines.append(f"| {r['symbol']} | {r['top_sm_bucket'] or '—'} | "
                     f"{r['n_drugs']} | {r['n_approved']} | {ex} |")
    lines.append("")
    lines.append("### Coverage")
    for k, v in cov.items():
        lines.append(f"- **{k}:** {v}")
    lines.append(f"\n### Active Phase 2/3 trials touching ≥1 member: {trial_count}")
    return "\n".join(lines)
```
