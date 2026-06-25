# Target Druggability — copy/paste snippets

## Setup

```python
import requests

API = "https://api.platform.opentargets.org/api/v4/graphql"
HEADERS = {"User-Agent": "omicos-clinical-translator/1.0",
           "Content-Type": "application/json"}

def gql(query, variables=None, timeout=45):
    r = requests.post(API, json={"query": query, "variables": variables or {}},
                      headers=HEADERS, timeout=timeout)
    r.raise_for_status()
    payload = r.json()
    if "errors" in payload:
        raise RuntimeError(payload["errors"])
    return payload["data"]
```

## Resolve gene symbol → Ensembl ID

```python
SEARCH = """
query Search($q: String!) {
  search(queryString: $q, entityNames: ["target"]) {
    hits { id name entity }
  }
}
"""

def ensembl_for_symbol(symbol):
    d = gql(SEARCH, {"q": symbol})
    hits = [h for h in d["search"]["hits"] if h["entity"] == "target"]
    return hits[0]["id"] if hits else None

ensg = ensembl_for_symbol("KRAS")  # → ENSG00000133703
```

## Full target card (tractability + drugs + associations)

```python
CARD = """
query Card($ensg: String!) {
  target(ensemblId: $ensg) {
    id approvedSymbol approvedName biotype
    tractability { label modality value }
    knownDrugs(size: 100) {
      count
      rows {
        drug { id name drugType maximumClinicalTrialPhase isApproved
               yearOfFirstApproval blackBoxWarning hasBeenWithdrawn }
        mechanismOfAction phase status
        disease { id name }
      }
    }
    associatedDiseases(page: { index: 0, size: 25 }) {
      count
      rows {
        disease { id name therapeuticAreas { name } }
        score
        datatypeScores { id score }
      }
    }
    safetyLiabilities { event eventId datasource }
  }
}
"""

card = gql(CARD, {"ensg": ensg})["target"]
```

## Tractability summary (top bucket per modality)

```python
def top_buckets(tract_rows):
    by_mod = {}
    for row in tract_rows:
        if not row["value"]:
            continue
        by_mod.setdefault(row["modality"], []).append(row["label"])
    return by_mod  # {modality: [labels in API order]}

print(top_buckets(card["tractability"]))
```

## Top-N disease associations as a table

```python
def disease_table(card, top_n=10):
    rows = card["associatedDiseases"]["rows"][:top_n]
    out = []
    for r in rows:
        scores = {s["id"]: s["score"] for s in r["datatypeScores"]}
        out.append({
            "disease": r["disease"]["name"],
            "overall": round(r["score"], 3),
            "genetics": round(scores.get("genetic_association", 0), 3),
            "somatic":  round(scores.get("somatic_mutation", 0), 3),
            "drug":     round(scores.get("known_drug", 0), 3),
            "pathway":  round(scores.get("affected_pathway", 0), 3),
            "lit":      round(scores.get("literature", 0), 3),
        })
    return out

for row in disease_table(card):
    print(row)
```

## Known drugs filtered by phase

```python
def drugs_by_phase(card, min_phase=3):
    rows = card["knownDrugs"]["rows"]
    PHASE_RANK = {"Phase IV": 4, "Phase III": 3, "Phase II": 2,
                  "Phase I": 1, "Approved": 5}
    keep = [r for r in rows
            if PHASE_RANK.get(r.get("phase", ""), 0) >= min_phase
            or r.get("drug", {}).get("isApproved")]
    return keep

approved_or_phase3 = drugs_by_phase(card, min_phase=3)
```

## Markdown dossier formatter

```python
def format_dossier(card):
    sym = card["approvedSymbol"]
    name = card["approvedName"]
    buckets = top_buckets(card["tractability"])
    dz = disease_table(card, top_n=5)
    drugs = drugs_by_phase(card, min_phase=3)[:5]

    lines = [
        f"## Target dossier: {sym} ({card['id']})",
        f"**Approved name:** {name}",
        f"**Biotype:** {card['biotype']}",
        "",
        "### Tractability",
    ]
    for mod, labels in buckets.items():
        lines.append(f"- **{mod}:** {labels[0]} (top bucket)")
    lines.append("")
    lines.append("### Top disease associations")
    lines.append("| Disease | Overall | Genetics | Somatic | Drug | Pathway | Literature |")
    lines.append("|---|---|---|---|---|---|---|")
    for r in dz:
        lines.append(f"| {r['disease']} | {r['overall']} | {r['genetics']} | "
                     f"{r['somatic']} | {r['drug']} | {r['pathway']} | {r['lit']} |")
    lines.append("")
    lines.append(f"### Approved + Phase 3+ drugs ({len(drugs)})")
    lines.append("| Drug | Type | Mechanism | Phase | Indication |")
    lines.append("|---|---|---|---|---|")
    for r in drugs:
        d = r["drug"]
        lines.append(f"| {d['name']} | {d['drugType']} | "
                     f"{r['mechanismOfAction']} | {r['phase']} | "
                     f"{r['disease']['name']} |")
    return "\n".join(lines)

print(format_dossier(card))
```

## Drug-direction query

```python
DRUG = """
query Drug($chembl: String!) {
  drug(chemblId: $chembl) {
    id name drugType yearOfFirstApproval isApproved
    maximumClinicalTrialPhase
    mechanismsOfAction { rows { mechanismOfAction targetName
                                 targets { id approvedSymbol } } }
    indications { rows { disease { id name } maxPhaseForIndication } }
    adverseEvents { count rows { name count logLR } }
  }
}
"""

imatinib = gql(DRUG, {"chembl": "CHEMBL941"})["drug"]
```

## Batch (multiple targets in one round-trip)

```python
# GraphQL aliases let us batch — same data API, fewer requests
BATCH = """
query Batch {
  t1: target(ensemblId: "ENSG00000133703") { approvedSymbol tractability { modality label value } }
  t2: target(ensemblId: "ENSG00000146648") { approvedSymbol tractability { modality label value } }
  t3: target(ensemblId: "ENSG00000141510") { approvedSymbol tractability { modality label value } }
}
"""

# For genuinely large batches (50+ targets), iterate with throttling
def batch_targets(ensg_list, pace=0.05):
    import time
    out = []
    for e in ensg_list:
        out.append(gql(CARD, {"ensg": e}))
        time.sleep(pace)
    return out
```
