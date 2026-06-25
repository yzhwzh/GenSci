# Clinical Trial Check — copy/paste snippets

## Setup

```python
import requests
from urllib.parse import urlencode

BASE = "https://clinicaltrials.gov/api/v2/studies"
HEADERS = {"User-Agent": "omicos-clinical-translator/1.0"}
```

## Pattern 1 — recruiting Phase 2/3 trials for a target

```python
def find_trials(query_term, statuses=("RECRUITING", "ACTIVE_NOT_RECRUITING"),
                phases=("PHASE2", "PHASE3"), page_size=50):
    r = requests.get(BASE, params={
        "query.term": query_term,
        "filter.overallStatus": "|".join(statuses),
        "filter.phase": "|".join(phases),
        "pageSize": page_size,
        "format": "json",
    }, headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()

data = find_trials("KRAS G12C inhibitor NSCLC")
print(f"matched {data['totalCount']} trials")
```

## Pattern 2 — pull a single trial by NCT ID

```python
def get_trial(nct_id):
    r = requests.get(f"{BASE}/{nct_id}", params={"format": "json"},
                     headers=HEADERS, timeout=30)
    r.raise_for_status()
    return r.json()

s = get_trial("NCT04839472")
p = s["protocolSection"]
print(p["identificationModule"]["briefTitle"])
print(p["statusModule"]["overallStatus"])
print(p["designModule"]["phases"])
```

## Pattern 3 — paginate all trials for an indication

```python
def all_trials(query_cond, page_size=200, max_pages=10):
    out, token = [], None
    for _ in range(max_pages):
        params = {"query.cond": query_cond, "pageSize": page_size, "format": "json"}
        if token:
            params["pageToken"] = token
        d = requests.get(BASE, params=params, headers=HEADERS, timeout=30).json()
        out.extend(d.get("studies", []))
        token = d.get("nextPageToken")
        if not token:
            break
    return out

studies = all_trials("non-small cell lung cancer")
```

## Pattern 4 — extract the agent's output table row

```python
def extract_row(study):
    p = study["protocolSection"]
    ident = p["identificationModule"]
    status = p["statusModule"]
    design = p.get("designModule", {})
    cond = p.get("conditionsModule", {})
    interv = p.get("armsInterventionsModule", {}).get("interventions", [])
    outc = p.get("outcomesModule", {}).get("primaryOutcomes", [])
    sponsor = p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {})
    return {
        "nct": ident.get("nctId"),
        "phase": "|".join(design.get("phases", [])) or "N/A",
        "status": status.get("overallStatus"),
        "n": design.get("enrollmentInfo", {}).get("count"),
        "intervention": "; ".join(i.get("name", "") for i in interv)[:80],
        "condition": "; ".join(cond.get("conditions", []))[:60],
        "sponsor": sponsor.get("name", ""),
        "primary_endpoint": (outc[0].get("measure", "")[:80] if outc else ""),
    }

rows = [extract_row(s) for s in data["studies"]]
```

## Pattern 5 — geo-filtered (active sites near a coordinate)

```python
# 200km radius from Boston (42.36, -71.06)
r = requests.get(BASE, params={
    "query.cond": "glioblastoma",
    "filter.overallStatus": "RECRUITING",
    "filter.geo": "distance(42.36,-71.06,200km)",
    "pageSize": 50,
    "format": "json",
}, headers=HEADERS, timeout=30)
```

## Pattern 6 — by lead sponsor (competitive intelligence)

```python
r = requests.get(BASE, params={
    "query.lead": "Mirati Therapeutics",
    "filter.overallStatus": "RECRUITING|ACTIVE_NOT_RECRUITING|COMPLETED",
    "pageSize": 100,
    "format": "json",
}, headers=HEADERS, timeout=30)
```
