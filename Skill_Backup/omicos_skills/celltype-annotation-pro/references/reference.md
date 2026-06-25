# OmicosAnno annotation — copy/paste (signed-template z-score API)

## Setup

```python
import os, json, time, numpy as np, requests
import scanpy as sc

API   = os.environ.get("OMICOS_SERVER_URL", "https://auth.omicverse.com")
TOKEN = os.environ["OMICOS_USER_TOKEN"]
HDRS  = {"Authorization": f"Bearer {TOKEN}"}
```

## Compute the per-cluster z-score dict (cluster-vs-rest)

```python
def cluster_zscores_via_ranking(adata, cluster_key, cluster_id, *,
                                hvg_only=True):
    """Build {gene: cluster-vs-rest z} via `scanpy.tl.rank_genes_groups`.

    The Wilcoxon `scores` are already cluster-vs-rest z-scores —
    exactly the input shape `/api/markers/score` expects. The
    alternative ("z-score adata.X globally then take cluster mean")
    silently collapses to ≈ 0 for clusters that dominate the cohort,
    so prefer this helper.

    Caches `rank_genes_groups` on `adata.uns`; re-runs only if the
    groupby key changes.
    """
    res = adata.uns.get("rank_genes_groups")
    needed = res is None or res.get("params", {}).get("groupby") != cluster_key
    if needed:
        sc.tl.rank_genes_groups(adata, groupby=cluster_key,
                                method="wilcoxon",
                                n_genes=adata.shape[1])
        res = adata.uns["rank_genes_groups"]

    cluster_id = str(cluster_id)
    names  = res["names"][cluster_id]
    scores = res["scores"][cluster_id]

    if hvg_only and "highly_variable" in adata.var.columns:
        hvg = set(adata.var.index[adata.var["highly_variable"]].tolist())
        return {g: float(s) for g, s in zip(names, scores) if g in hvg}
    return {g: float(s) for g, s in zip(names, scores)}
```

## Score one cluster

```python
def score_cluster(adata, cluster_key, cluster_id, *,
                  species, tissue=None, disease=None,
                  top_n=10, hvg_only=True):
    z = cluster_zscores_via_ranking(adata, cluster_key, cluster_id,
                                    hvg_only=hvg_only)
    r = requests.post(f"{API}/api/markers/score",
                      headers=HDRS,
                      json={
                          "cluster_zscores": z,
                          "species": species, "tissue": tissue, "disease": disease,
                          "top_n": top_n,
                          "include_negative_markers": True,
                      },
                      timeout=60)
    if r.status_code == 403:
        d = r.json().get("detail", {})
        if d.get("code") == "pro_required":
            raise RuntimeError(
                f"celltype-annotation-pro requires a Pro plan "
                f"(current: {d.get('user_plan','?')})."
            )
    if r.status_code == 503:
        raise RuntimeError("OmicosAnno atlas is not loaded on the server.")
    r.raise_for_status()
    return r.json()
```

## Fetch top-10 candidates per cluster (no auto-labelling)

```python
def fetch_candidates_per_cluster(adata, cluster_key="leiden_auto", *,
                                 species, tissue, disease=None,
                                 hvg_only=True):
    """Fetch top-10 atlas candidates per cluster. Writes:
       adata.uns['celltype_anno_ov_candidates']  — {cluster_id: response_dict}

    DOES NOT write `adata.obs['celltype_anno_ov']`. Picking the
    label from each cluster's top-10 is the agent's job (see
    "Agent's biological re-rank" below) — auto-assigning
    `candidates[0]['cell_name']` is the failure mode that the agent
    prompt explicitly forbids.
    """
    annotations = {}
    for cluster in adata.obs[cluster_key].cat.categories:
        try:
            resp = score_cluster(adata, cluster_key, cluster,
                                 species=species, tissue=tissue, disease=disease,
                                 hvg_only=hvg_only, top_n=10)
            annotations[cluster] = resp
            cands = resp["candidates"]
            n = len(cands)
            top_names = "; ".join(c["cell_name"][:30] for c in cands[:3])
            print(f"cluster {cluster}: fetched {n} candidates  top-3: {top_names}")
        except Exception as e:
            annotations[cluster] = {"error": str(e), "candidates": []}
            print(f"cluster {cluster}: ERROR {e!s}")
    adata.uns["celltype_anno_ov_candidates"] = annotations
    return annotations
```

## Agent's biological re-rank

After `fetch_candidates_per_cluster`, the agent (the LLM session
running this skill) reads each cluster's `top_supporting` /
`top_conflicting` lists itself and emits a per-cluster decision
dict. The agent's own reasoning IS the validator — there is no
separate Python LLM call.

The agent's biology rules (apply to each cluster independently):

1. **Reject niche / proliferation / disease-state candidates that
   win by accidentally matching the cluster's strongest single
   marker.** Examples: `splanchnic mesodermal cell` (ISL1 alone),
   `senescent cell` (CDKN1A alone), `Mesothelial proliferative`
   (MKI67/TOP2A + some keratins).
2. **Prefer multi-marker canonical entries** even if their `score`
   is slightly lower than a 1-marker leaf, when their
   `top_supporting` is broader and biologically coherent.
3. **`top_conflicting` outweighs `top_supporting`** → label
   `Unknown`. Don't force a positive call.
4. **`score_raw < 0`** → net counter-evidence → label `Unknown`.
5. **Cell-cycle / proliferation markers mark *state*, not
   *lineage*.** When the cluster's top z is dominated by
   MKI67 / TOP2A / CDK1 / AURKB / CCNB1/2 / PCNA / BIRC5 / TYMS,
   don't pick an atlas entry like "Mki67-positive beta cell"
   just because its top_supporting also leans on those genes.
   Look further down in `top_supporting` (and at
   `rank_genes_groups`) for the underlying lineage markers
   (KRT18/KRT19/CLDN3/SPP1 for ductal, GCG/IRX2/ARX for alpha,
   INS/IAPP/PDX1 for beta, etc). Emit a compound label like
   "proliferating pancreatic ductal cell" — not a raw atlas
   entry for a different lineage. If you can't find lineage
   markers under the proliferation signal, use `Unknown` + `low`.
6. **Don't read `obs['clusters']` / `obs['cell_type']` /
   `obs['predicted_celltype']` to break ties.** Those are
   ground-truth labels in many published datasets — using them
   as evidence is data leakage. (They become a `prior_label_*`
   side column in the audit CSV; see step 6 of the agent prompt.)

After the agent reasons through every cluster, **first print
the complete `final` dict in chat** (so the user can audit each
decision before it lands in obs), then run one Python cell to
materialise it:

```python
# 1. Show the user the dict BEFORE writing. Agent prints this as a
#    chat message or markdown table — not buried inside a code cell.
final = {
    "0": {"selected_celltype": "<celltype or Unknown>",
          "confidence": "high|medium|low",
          "reasoning": "<one sentence — why this candidate, why not the score-#1>",
          "key_markers": ["GENE1","GENE2","..."]},
    # ... one row per cluster
}

# 2. THEN run this cell to apply the decisions.
labels = {clu: v["selected_celltype"] for clu, v in final.items()}
adata.obs["celltype_anno_ov"] = adata.obs[cluster_key].map(labels)
adata.uns["celltype_anno_ov_decisions"] = final
```

## Audit CSV

```python
import pandas as pd

# Pre-existing obs columns to surface as side audit info (NOT evidence).
# Detected automatically and added as `prior_label_<column>` columns.
PRIOR_LABEL_OBS_KEYS = (
    "clusters", "clusters_coarse", "cell_type", "cell_type_coarse",
    "celltype", "predicted_celltype", "manual_annotation",
    "author_celltype",
)

def annotation_table(adata, by_cluster, cluster_key, *,
                     llm_decisions=None):
    # Per-cluster majority of any pre-existing label-like column.
    priors = {}
    for col in PRIOR_LABEL_OBS_KEYS:
        if col in adata.obs.columns and col != cluster_key:
            priors[col] = (adata.obs.groupby(cluster_key, observed=True)
                           [col].agg(lambda s: s.mode().iloc[0]
                                     if not s.mode().empty else None))

    cluster_sizes = adata.obs[cluster_key].value_counts().to_dict()
    rows = []
    for cluster, resp in by_cluster.items():
        decision = (llm_decisions or {}).get(cluster) or {}
        prior_cols = {f"prior_label_{col}": priors[col].get(cluster)
                      for col in priors}
        for c in resp["candidates"][:5]:
            rows.append({
                "cluster": cluster,
                "n_cells": cluster_sizes.get(cluster),
                "rank": c["rank"],
                "cell_type": c["cell_name"],
                "cl_id": c.get("cl_id"),
                "score": c["score"],
                "score_raw": c["score_raw"],
                "template_l2": c["template_l2"],
                "n_pos_seen": c["n_positive_seen"],
                "n_pos_total": c["n_positive_total"],
                "n_neg_seen": c["n_negative_seen"],
                "supporting": "; ".join(
                    f'{h["gene"]}({h["contribution"]:+.2f})'
                    for h in c["top_supporting"][:10]
                ),
                "conflicting": "; ".join(
                    f'{h["gene"]}({h["contribution"]:+.2f})'
                    for h in c["top_conflicting"][:5]
                ),
                "evidence_pmids": "; ".join(c["evidence_pmids"][:5]),
                # Agent's biological decision (step 5). Repeated on
                # every row for this cluster so the CSV is denormalised
                # and easy to spreadsheet-filter.
                "your_selected_celltype": decision.get("selected_celltype"),
                "confidence": decision.get("confidence"),
                "reasoning": decision.get("reasoning"),
                # Pre-existing label-like columns from the source
                # dataset, surfaced as side audit info. NOT inputs to
                # the agent's decision (step 5 forbids that).
                **prior_cols,
            })
    return pd.DataFrame(rows)

# tbl = annotation_table(adata, adata.uns["celltype_anno_ov_candidates"],
#                        cluster_key="leiden_auto",
#                        llm_decisions=adata.uns["celltype_anno_ov_decisions"])
# tbl.to_csv("outputs/celltype_anno_ov_candidates.csv", index=False)
```

## End-to-end script

```python
import scanpy as sc

adata = sc.read_h5ad("outputs/clustered.h5ad")

# 1. Fetch top-10 candidates per cluster — no label assignment yet.
#    Writes adata.uns['celltype_anno_ov_candidates'].
fetch_candidates_per_cluster(
    adata, "leiden_auto",
    species="Human", tissue="blood",
)

# 2. Biological re-rank.
#    The agent (the LLM session running this skill) walks every
#    cluster's `celltype_anno_ov_candidates[cluster_id]['candidates']` and
#    writes its decisions into the `final` dict directly — see the
#    "Agent's biological re-rank" section above for the rule set.
#    `final` is authored by the agent, not auto-generated.
final = {
    # "0": {"selected_celltype": "...", "confidence": "high|medium|low",
    #       "reasoning": "...", "key_markers": [...]},
    # ... one entry per cluster
}

# 3. Materialise the decisions.
labels = {c: v["selected_celltype"] for c, v in final.items()}
adata.obs["celltype_anno_ov"] = adata.obs["leiden_auto"].map(labels)
adata.uns["celltype_anno_ov_decisions"] = final
adata.write_h5ad("outputs/annotated.h5ad")
```

## Inventory helpers (public — no auth needed)

```python
def list_tissues(species="Human"):
    r = requests.get(f"{API}/api/markers/tissues",
                     params={"species": species}, timeout=15)
    r.raise_for_status(); return r.json()["tissues"]

def list_celltypes(tissue, species="Human", polarity="positive"):
    r = requests.get(f"{API}/api/markers/celltypes",
                     params={"tissue": tissue, "species": species,
                             "polarity": polarity, "limit": 500}, timeout=15)
    r.raise_for_status(); return r.json()["celltypes"]

def list_diseases(tissue=None):
    r = requests.get(f"{API}/api/markers/diseases",
                     params={"tissue": tissue} if tissue else None, timeout=15)
    r.raise_for_status(); return r.json()["diseases"]
```

---

# Pattern 4 — dual-channel + voting (AUCell + signed-template)

Pattern 4 runs **two independent annotation channels in parallel**
and votes between them per cluster:

- **Channel A** (broad recall): `POST /api/markers/score` — server-
  side L2-normalised signed-template inner product, scans every cell
  type in scope. Same as Patterns 1-3.
- **Channel B** (precise, agent-led): client picks a roster from the
  scope's canonical list, fetches +/- markers via
  `GET /api/markers/celltype_markers`, runs AUCell per cell locally
  (per-cell rank-based scoring, robust to dropout, captures intra-
  cluster heterogeneity).

Both channels return canonical names + cl_ids from the same atlas
vocabulary, but Channel A's full-scope scan often surfaces hyper-
specific composites (`MHC-II-high monocyte`, `transitional memory
CD4 positive T cell`) that don't string-match Channel B's broad
roster names even when they're the same lineage. So we don't
auto-vote — `format_for_agent` just lays out both channels' top-K
+ supporting markers, and the agent commits with biological
judgment (same as Pattern 3).

## Tissue-roster prompt (adapted from GPTBioInsightor)

Adapts huang-sh/GPTBioInsightor's `PRE_CELLTYPE_PROMPT1/2 + MERGE`
(BSD-3-Clause). We constrain the agent's output to the canonical
list returned by `/celltypes` so the names resolve on
`/celltype_markers` (no fuzzy matcher server-side).

```
<Input>
  <Biological_context>
    {background}             # e.g. "Human Healthy Donor PBMCs"
  </Biological_context>
  <Canonical_celltype_list>
    {celltypes_in_scope}     # one canonical cell_name per line
  </Canonical_celltype_list>
</Input>

<Task>
Within the Biological_context, select 15-25 cell types from the
Canonical_celltype_list that are most likely to be observed in
scRNA-seq of this sample.

Pick verbatim names — the server has no fuzzy matcher. Cover the
broad lineages first (T, B, NK, monocyte, DC, neutrophil,
platelet/megakaryocyte for PBMCs), then add refined subtypes that
exist in the canonical list. Exclude tissue-implausible entries.

Output a single JSON array of cell_name strings, no commentary.
</Task>
```

## Channel B — fetch templates + run AUCell (via omicverse)

omicverse ships AUCell out of the box —
`ov.single.pathway_aucell_enrichment(adata, pathways_dict, ...)`
takes a `{signature_name: [gene_symbols]}` dict and writes one
column per signature into `adata.obs` in a single bulk pass. We
use it directly; no need for a self-contained AUCell.

Pass the positive and negative marker sets as **separate** entries
in the pathways dict, then subtract on the client to get the
signed per-cell score.

```python
import omicverse as ov

def fetch_templates(cell_names, *, species, tissue, disease=None):
    r = requests.get(
        f"{API}/api/markers/celltype_markers",
        headers={"Authorization": f"Bearer {TOKEN}"},
        params={"cell_names": "|".join(cell_names),
                "species": species, "tissue": tissue,
                "disease": disease, "include_negative": "true"},
        timeout=60,
    )
    if r.status_code == 403 and r.json().get("detail", {}).get("code") == "pro_required":
        raise RuntimeError("OmicosAnno annotation is Pro-only.")
    r.raise_for_status()
    return r.json()["templates"]


def channel_b_per_cluster(adata, cluster_key, *, roster,
                          species, tissue, disease=None,
                          auc_threshold=0.05, num_workers=4):
    """Returns ({cluster_id: [{cell_name, cl_id, score, rank, ...}]},
                templates list).

    Per-cluster score = mean signed AUCell across cells in the cluster,
    where signed AUCell = positive_marker_AUCell − negative_marker_AUCell.

    AUCell runs on log-normalised counts (NOT scaled/centered data).
    If your `adata.X` has been scaled in place, store the lognorm copy
    on `adata.layers['lognorm']` and pass a view that uses that layer
    as X, or run AUCell before scaling.
    """
    import numpy as np
    import pandas as pd

    templates = fetch_templates(roster, species=species, tissue=tissue,
                                disease=disease)
    if not templates:
        return ({str(clu): [] for clu in adata.obs[cluster_key].cat.categories},
                templates)

    # Build one pathways_dict with pos__/neg__ prefixed names.
    pathways_dict = {}
    for t in templates:
        pos_genes = [m["gene"] for m in t["positive"]]
        if pos_genes:
            pathways_dict[f"pos__{t['cell_name']}"] = pos_genes
        neg_genes = [m["gene"] for m in t["negative"]]
        if neg_genes:
            pathways_dict[f"neg__{t['cell_name']}"] = neg_genes

    # Single bulk AUCell pass. Returns a NEW AnnData of shape
    # (n_cells, n_signatures) — adata.obs is NOT modified in place.
    adata_aucs = ov.single.pathway_aucell_enrichment(
        adata, pathways_dict,
        AUC_threshold=auc_threshold,
        num_workers=num_workers,
    )

    # Pull AUCell scores into a DataFrame keyed by pathway name.
    X = adata_aucs.X
    if hasattr(X, "toarray"):
        X = X.toarray()
    auc_df = pd.DataFrame(
        np.asarray(X),
        index=adata_aucs.obs_names,
        columns=adata_aucs.var_names,
    )

    # Combine pos − neg into a signed AUCell DataFrame per cell type.
    signed = {}
    for t in templates:
        pos_col, neg_col = f"pos__{t['cell_name']}", f"neg__{t['cell_name']}"
        pos = auc_df[pos_col] if pos_col in auc_df.columns else 0.0
        neg = auc_df[neg_col] if neg_col in auc_df.columns else 0.0
        signed[t["cell_name"]] = pos - neg
    signed_df = pd.DataFrame(signed, index=auc_df.index)

    # Reindex to adata.obs and group by cluster to get cluster means.
    signed_df = signed_df.reindex(adata.obs.index)
    means = signed_df.groupby(adata.obs[cluster_key], observed=True).mean()

    out = {}
    tmpl_by_name = {t["cell_name"]: t for t in templates}
    for clu, row in means.iterrows():
        ranked = row.sort_values(ascending=False)
        out[str(clu)] = [
            {
                "cell_name": cell_name,
                "cl_id": tmpl_by_name[cell_name]["cl_id"],
                "score": float(score),
                "rank": i + 1,
                "n_positive": len(tmpl_by_name[cell_name]["positive"]),
                "n_negative": len(tmpl_by_name[cell_name]["negative"]),
            }
            for i, (cell_name, score) in enumerate(ranked.items())
        ]
    return out, templates
```

## Format the dual-channel payload — agent decides

The agent (this LLM session) makes the final call by reading both
channels' top-K side by side, looking at supporting markers and
PMIDs, and applying biological judgment. The code below just
*assembles* a clean payload; it does **NOT** vote, score, label
agreement, or set confidence. Those are agent decisions.

Why not an auto-vote layer? In practice Channel A's full-scope
scan surfaces hyper-specific atlas entries (`MHC-II-high monocyte`,
`S100A+ classical monocyte`, `transitional memory CD4 positive T
cell`, `platelet`) that don't string- or cl_id-match Channel B's
broad roster names (`CD14-positive, CD16-negative classical
monocyte`, `CD4-positive, alpha-beta T cell`, `megakaryocyte`).
A strict set-match auto-vote then labels these as "disagreement"
even when both channels are clearly the same lineage. Loose-match
heuristics over-trigger in the opposite direction (NK cell ≈
NK T cell). The LLM agent reading the actual gene markers makes
this call accurately; encoding it in code is worse on PBMC8k.

```python
def format_for_agent(channel_a, channel_b_for_cluster, *,
                    top_a=5, top_b=3):
    """Build a side-by-side payload of both channels for one cluster.

    Returns a dict shaped for the agent's reading, with NO automated
    decisions. The agent reads channel_a + channel_b + each candidate's
    top_supporting / top_conflicting / evidence_pmids and emits the
    final label dict by hand.
    """
    return {
        "channel_a": [                     # /score, signed-template, server-side
            {
                "rank": c["rank"],
                "cell_name": c["cell_name"],
                "cl_id": c.get("cl_id"),
                "score": c["score"],
                "n_positive_seen": c.get("n_positive_seen"),
                "n_negative_seen": c.get("n_negative_seen"),
                "top_supporting": c.get("top_supporting", [])[:6],
                "top_conflicting": c.get("top_conflicting", [])[:4],
                "evidence_pmids": c.get("evidence_pmids", [])[:5],
            }
            for c in channel_a[:top_a]
        ],
        "channel_b": [                     # AUCell, local, per-cell aggregated
            {
                "rank": c["rank"],
                "cell_name": c["cell_name"],
                "cl_id": c.get("cl_id"),
                "score": c["score"],
                "n_positive": c.get("n_positive"),
                "n_negative": c.get("n_negative"),
            }
            for c in channel_b_for_cluster[:top_b]
        ],
        "note": (
            "Agent: read channel_a (server-side signed-template, full "
            "scope) and channel_b (local AUCell on roster) together. "
            "Channel A surfaces atlas entries the roster missed; "
            "Channel B confirms which roster entries actually fire in "
            "the cluster's cells. If both point at the same lineage "
            "(even with different cell_name strings, e.g. "
            "'non-classical monocyte' vs 'CD14-low, CD16-positive "
            "monocyte'), accept it. If Channel A's top-1 has heavy "
            "top_conflicting, demote. If neither lineage is "
            "biologically clean, label Unknown."
        ),
    }
```

## End-to-end Pattern 4 driver

```python
def run_pattern_4(adata, cluster_key, *,
                  species, tissue, disease=None,
                  background, roster_picker):
    """`roster_picker(canonical_list, background)` is the agent's
    roster-emission step. For the LLM session this is the agent
    reading the Tissue-roster prompt + returning the list directly.
    For non-LLM tests, pass a hand-coded list."""
    celltypes = list_celltypes(tissue, species=species)
    roster = roster_picker(celltypes, background)

    a_per_cluster = {
        str(clu): score_cluster(adata, cluster_key, clu,
                                species=species, tissue=tissue,
                                disease=disease, top_n=10)["candidates"]
        for clu in adata.obs[cluster_key].cat.categories
    }
    b_per_cluster, templates = channel_b_per_cluster(
        adata, cluster_key, roster=roster,
        species=species, tissue=tissue, disease=disease,
    )
    payloads = {
        clu: format_for_agent(a_per_cluster[clu], b_per_cluster[clu])
        for clu in a_per_cluster
    }
    adata.uns["celltype_anno_ov_pattern4"] = {
        "roster": roster,
        "channel_a": a_per_cluster,
        "channel_b": b_per_cluster,
        "payloads": payloads,
        "templates": templates,
    }
    return payloads
```

After `run_pattern_4` returns, the agent walks each
`payloads[cluster_id]` — reads `channel_a` + `channel_b` + the per-
candidate `top_supporting` / `top_conflicting` / `evidence_pmids` —
and writes the `final` dict by hand, exactly as in the "Agent's
biological re-rank" section above. Then materialise the labels into
`adata.obs["celltype_anno_ov"]`.

## When to use which Pattern

| Pattern | Endpoints | Per-cluster cost | Best for |
|---|---|---|---|
| 1-3   | `/score` | one server call | quick baseline; familiar lineages |
| 4     | `/score` + `/celltype_markers` + local UCell | two server calls + local pass | careful annotation; uncertain biology; intra-cluster heterogeneity matters; sanity check on /score's top-1 |
