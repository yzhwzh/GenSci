# Variant Pathogenicity Pro — copy/paste snippets

## Setup

```python
import os, requests

EUTILS = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
GNOMAD = "https://gnomad.broadinstitute.org/api"
HEADERS = {"User-Agent": "omicos-clinical-translator/1.0"}
NCBI_API_KEY = os.environ.get("NCBI_API_KEY", "")

def _ncbi(params):
    if NCBI_API_KEY:
        params["api_key"] = NCBI_API_KEY
    return params
```

## ClinVar — esearch + esummary

```python
def clinvar_ids(query, retmax=20):
    r = requests.get(f"{EUTILS}/esearch.fcgi",
                     params=_ncbi({"db": "clinvar", "term": query,
                                   "retmode": "json", "retmax": retmax}),
                     headers=HEADERS, timeout=30).json()
    return r["esearchresult"]["idlist"]

def clinvar_summaries(ids):
    if not ids:
        return []
    r = requests.get(f"{EUTILS}/esummary.fcgi",
                     params=_ncbi({"db": "clinvar", "id": ",".join(ids),
                                   "retmode": "json"}),
                     headers=HEADERS, timeout=30).json()
    return [r["result"][i] for i in r["result"]["uids"] if i in r["result"]]
```

## ClinVar — concise classification table

```python
def classify(query):
    ids = clinvar_ids(query)
    rows = []
    for s in clinvar_summaries(ids):
        germ = s.get("germline_classification", {})
        rows.append({
            "accession":  s.get("accession"),
            "title":      (s.get("title") or "")[:120],
            "classification": germ.get("description"),
            "review":     germ.get("review_status"),
            "last_eval":  germ.get("last_evaluated"),
            "submitters": s.get("number_submitters"),
        })
    return rows

for r in classify("BRCA1[gene] AND c.5266dupC"):
    print(r["classification"], r["review"], r["accession"])
```

## ClinVar — variants by gene with filter

```python
def gene_patho_variants(gene, top=50):
    """All ClinVar pathogenic / likely pathogenic variants for a gene."""
    term = (f"{gene}[gene] AND "
            "(clinsig_pathogenic[Properties] OR "
            "clinsig_likely_pathogenic[Properties])")
    ids = clinvar_ids(term, retmax=top)
    return classify(term)[:top]
```

## gnomAD — variant lookup

```python
VARIANT_Q = """
query Variant($id: String!, $ds: DatasetId!) {
  variant(variantId: $id, dataset: $ds) {
    variantId rsids flags
    exome  { ac an af populations { id ac an af } }
    genome { ac an af populations { id ac an af } }
    clinvar { clinical_significance review_status gold_stars }
  }
}
"""

def variant_freq(variant_id, dataset="gnomad_r4"):
    r = requests.post(GNOMAD, json={"query": VARIANT_Q,
                                     "variables": {"id": variant_id, "ds": dataset}},
                      headers=HEADERS, timeout=30).json()
    if r.get("errors"):
        return None
    return r["data"]["variant"]

v = variant_freq("17-43071077-G-A")
```

## gnomAD — gene constraint

```python
GENE_Q = """
query Gene($sym: String!) {
  gene(gene_symbol: $sym, reference_genome: GRCh38) {
    symbol gene_id
    gnomad_constraint {
      pLI oe_lof oe_lof_lower oe_lof_upper
      oe_mis oe_mis_lower oe_mis_upper
      mis_z syn_z
    }
  }
}
"""

def gene_constraint(symbol):
    r = requests.post(GNOMAD, json={"query": GENE_Q,
                                     "variables": {"sym": symbol}},
                      headers=HEADERS, timeout=30).json()
    g = r.get("data", {}).get("gene")
    return g["gnomad_constraint"] if g else None

print(gene_constraint("BRCA1"))
```

## Per-ancestry AF table

```python
ANC = {"afr": "African", "amr": "Admixed American", "asj": "Ashkenazi Jewish",
       "eas": "East Asian", "fin": "Finnish", "nfe": "Non-Finnish European",
       "sas": "South Asian", "mid": "Middle Eastern",
       "remaining": "Other"}

def per_ancestry_af(v):
    rows = []
    for label, pops_field in [("Exomes", v.get("exome")),
                              ("Genomes", v.get("genome"))]:
        if not pops_field:
            continue
        for pop in pops_field.get("populations", []):
            if "_" in pop["id"]:           # skip sex-stratified sub-buckets
                continue
            af = pop["ac"] / pop["an"] if pop["an"] else 0
            rows.append({"source": label, "ancestry": ANC.get(pop["id"], pop["id"]),
                         "ac": pop["ac"], "an": pop["an"], "af": af})
    return rows
```

## Combined card formatter

```python
def variant_card_md(variant_id_gnomad, hgvs_or_rsid, gene_symbol):
    cv = classify(hgvs_or_rsid)
    v = variant_freq(variant_id_gnomad)
    g = gene_constraint(gene_symbol)

    lines = [f"## Variant: {hgvs_or_rsid}", ""]
    if v:
        af_ex = v["exome"]["af"] if v.get("exome") else None
        af_gn = v["genome"]["af"] if v.get("genome") else None
        lines.append(f"**gnomAD AF:** exome={af_ex}  genome={af_gn}")
        lines.append(f"**rsIDs:** {', '.join(v.get('rsids') or []) or '—'}")
    if g:
        lines.append(f"**Gene constraint:** pLI={g['pLI']:.2f}  "
                     f"LOEUF={g['oe_lof_upper']:.2f}")
    lines.append("\n### ClinVar")
    if not cv:
        lines.append("(no ClinVar record)")
    else:
        lines.append("| Accession | Classification | Review status | Submitters |")
        lines.append("|---|---|---|---|")
        for r in cv[:10]:
            lines.append(f"| {r['accession']} | {r['classification']} | "
                         f"{r['review']} | {r['submitters']} |")
    if v:
        rows = per_ancestry_af(v)
        if rows:
            lines.append("\n### Per-ancestry allele frequency")
            lines.append("| Source | Ancestry | AC | AN | AF |")
            lines.append("|---|---|---|---|---|")
            for r in rows:
                lines.append(f"| {r['source']} | {r['ancestry']} | "
                             f"{r['ac']} | {r['an']} | {r['af']:.2e} |")
    return "\n".join(lines)

print(variant_card_md("17-43071077-G-A", "rs80357906", "BRCA1"))
```

## ACMG signal helpers

```python
def acmg_pm2(af, threshold=1e-4):
    """PM2 supporting — variant absent or extremely rare in population."""
    return (af is None) or (af < threshold)

def acmg_ba1(af, threshold=0.05):
    """BA1 standalone benign — common in population."""
    return (af is not None) and (af >= threshold)

def acmg_pvs1_eligible(gene_constraint):
    """PVS1 strong evidence needs LOF-intolerant gene."""
    if not gene_constraint:
        return False
    pli = gene_constraint.get("pLI") or 0
    loeuf = gene_constraint.get("oe_lof_upper") or 1.0
    return pli > 0.9 or loeuf < 0.35
```
