# Adverse Events Pro — copy/paste snippets

## Setup

```python
import os, requests

BASE = "https://api.fda.gov/drug/event.json"
HEADERS = {"User-Agent": "omicos-clinical-translator/1.0"}
API_KEY = os.environ.get("OPENFDA_API_KEY", "")

def _params(extra):
    p = dict(extra)
    if API_KEY:
        p["api_key"] = API_KEY
    return p

def query(**params):
    r = requests.get(BASE, params=_params(params), headers=HEADERS, timeout=30)
    if r.status_code == 404:
        return {"meta": {"results": {"total": 0}}, "results": []}
    r.raise_for_status()
    return r.json()
```

## Drug → total report count

```python
def count_for_drug(drug, role="active_ingredient"):
    q = f'patient.drug.openfda.{role}:"{drug}"'
    return query(search=q, limit=1)["meta"]["results"]["total"]
```

## Top reactions per drug (aggregation)

```python
def top_reactions(drug, top=20, role="active_ingredient"):
    q = f'patient.drug.openfda.{role}:"{drug}"'
    return query(search=q,
                 count="patient.reaction.reactionmeddrapt.exact",
                 limit=top)["results"]
```

## Severity flags one-by-one

```python
SERIOUS_FLAGS = [
    ("Death",            "seriousnessdeath"),
    ("Life-threatening", "seriousnesslifethreatening"),
    ("Hospitalization",  "seriousnesshospitalization"),
    ("Disability",       "seriousnessdisability"),
    ("Congenital",       "seriousnesscongenitalanomali"),
    ("Other serious",    "seriousnessother"),
]

def severity_breakdown(drug, role="active_ingredient"):
    drug_q = f'patient.drug.openfda.{role}:"{drug}"'
    out = {"total": count_for_drug(drug, role)}
    for label, flag in SERIOUS_FLAGS:
        n = query(search=f"{drug_q} AND {flag}:1", limit=1)["meta"]["results"]["total"]
        out[label] = n
    return out
```

## Reaction → drug ranking

```python
def drugs_for_reaction(reaction_pt, top=20):
    """reaction_pt must be UPPERCASE MedDRA Preferred Term."""
    q = f'patient.reaction.reactionmeddrapt.exact:"{reaction_pt}"'
    return query(search=q,
                 count="patient.drug.openfda.active_ingredient.exact",
                 limit=top)["results"]
```

## Time trend (reports per year)

```python
def yearly_trend(drug, role="active_ingredient"):
    q = f'patient.drug.openfda.{role}:"{drug}"'
    return query(search=q, count="receiptdate.year", limit=50)["results"]
```

## Demographic stratification

```python
def by_sex(drug, role="active_ingredient"):
    q = f'patient.drug.openfda.{role}:"{drug}"'
    rows = query(search=q, count="patient.patientsex", limit=10)["results"]
    return {{"1": "Male", "2": "Female", "0": "Unknown"}.get(r["term"], r["term"]): r["count"]
            for r in rows}

def by_country(drug, role="active_ingredient", top=10):
    q = f'patient.drug.openfda.{role}:"{drug}"'
    return query(search=q, count="occurcountry.exact", limit=top)["results"]
```

## Markdown signal report

```python
def signal_report(drug):
    n_total = count_for_drug(drug)
    rxns = top_reactions(drug, top=10)
    sev = severity_breakdown(drug)
    trend = yearly_trend(drug)
    sex = by_sex(drug)

    lines = [
        f"## FAERS signal: {drug}",
        f"**Total reports:** {n_total:,}",
        "",
        "### Top 10 reactions",
        "| Reaction | N | % of drug |",
        "|---|---|---|",
    ]
    for r in rxns[:10]:
        pct = 100 * r["count"] / max(n_total, 1)
        lines.append(f"| {r['term'].title()} | {r['count']:,} | {pct:.1f}% |")
    lines.append("\n### Severity")
    lines.append("| Outcome | N |")
    lines.append("|---|---|")
    for label, _flag in SERIOUS_FLAGS:
        lines.append(f"| {label} | {sev.get(label, 0):,} |")
    lines.append("\n### Demographics — sex")
    for k, v in sex.items():
        lines.append(f"- {k}: {v:,}")
    lines.append("\n⚠️ FAERS limitations: voluntary, no denominator, "
                 "association ≠ causation, duplicates possible.")
    return "\n".join(lines)

print(signal_report("imatinib"))
```

## Co-reported reactions (which reactions cluster on the same report?)

```python
def co_reactions(drug, reaction_pt, top=15):
    q = (f'patient.drug.openfda.active_ingredient:"{drug}" AND '
         f'patient.reaction.reactionmeddrapt.exact:"{reaction_pt}"')
    return query(search=q,
                 count="patient.reaction.reactionmeddrapt.exact",
                 limit=top + 1)["results"]
```

## Drug-reaction pair count (for PRR)

```python
def pair_count(drug, reaction_pt):
    q = (f'patient.drug.openfda.active_ingredient:"{drug}" AND '
         f'patient.reaction.reactionmeddrapt.exact:"{reaction_pt}"')
    return query(search=q, limit=1)["meta"]["results"]["total"]
```
