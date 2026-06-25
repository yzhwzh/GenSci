# celltype_anno_ov — copy/paste templates

These are the four prompt blocks the agent talks through in chat, plus
two optional variants (subtype, check). OmicVerse provides the Python
pieces below.

## Setup — extract markers (the only Python step)

```python
import omicverse as ov
import scanpy as sc

adata = sc.read_h5ad("outputs/clustered.h5ad")

marker_dict = ov.single.get_celltype_marker(
    adata,
    clustertype="leiden",
    log2fc_min=2,
    pval_cutoff=0.05,
    topgenenumber=15,
    method="wilcoxon",
    rank=True,
)

# Drop ribosomal / mitochondrial / Ensembl-id genes — they crowd the top
# DE list without helping lineage assignment.
def _drop_uninformative(genes):
    return [g for g in genes
            if not g.startswith(("MT-", "Mt-", "mt-",
                                 "RPL", "RPS", "Rpl", "Rps",
                                 "ENSG", "ENSMUSG"))]
marker_dict = {k: _drop_uninformative(v)[:15] for k, v in marker_dict.items()}

background = "Human Healthy Donor PBMCs"   # species + tissue + (optional) disease
```

If `ov.single.get_celltype_marker` is unavailable in the user's
OmicVerse install, fall back to scanpy directly:

```python
sc.tl.rank_genes_groups(adata, "leiden", method="wilcoxon")
marker_dict = {
    str(g): sc.get.rank_genes_groups_df(adata, group=str(g))
              .query("logfoldchanges > 0.5 and pvals_adj < 0.05")
              ["names"].head(15).tolist()
    for g in adata.obs["leiden"].cat.categories
}
marker_dict = {k: _drop_uninformative(v)[:15] for k, v in marker_dict.items()}
```

## Optional setup — pathway enrichment per cluster

```python
pathway_per_cluster = {}
for cluster, genes in marker_dict.items():
    if not genes:
        pathway_per_cluster[cluster] = {}
        continue
    enr = ov.bulk.geneset_enrichment(
        gene_list=genes,
        pathway_dict={"GO_BP": "go_bp", "KEGG": "kegg"},
        organism="human",   # or "mouse"
    )
    pathway_per_cluster[cluster] = {
        db: enr.query(f"source == '{db}' and Adjusted_P < 0.05")
              ["term_name"].head(5).tolist()
        for db in ("GO_BP", "KEGG")
    }
```

Without pathway enrichment, just pass `pathway_per_cluster = {}` and
the rubric falls back to the 70/30 marker+context split.

## Step 1 prompt — Candidate Roster

The agent runs ONE chat turn (no per-cluster data yet) with this
template, then pins the response in chat for re-use in Step 2.

```
Within the biological context "{background}", list the {N_clusters}
most likely broad cell types commonly detected in scRNA-Seq data here.
For each, provide:
  - 3-5 classical markers (the ones any scRNA paper would cite)
  - 1-3 plausible cell states relevant to this context

Prioritise (when applicable to this tissue):
  - Stromal: fibroblasts, stellate, endothelial, pericytes, vSMCs
  - Epithelial / parenchymal lineages
  - Major immune lineages: T (CD4/CD8/Treg), B, NK, monocytes,
    macrophages, dendritic cells, neutrophils, mast cells
  - Tissue-resident populations specific to this organ

Exclude biologically implausible cell types for this context.

Output:
  Candidate Roster:
  [celltype1]: [classical markers]
    - [state1]: [state markers], [phenotype]
    - [state2]: [state markers], [phenotype]
  [celltype2]: ...
```

## Step 2 prompt — Per-cluster top-3

For each `cluster_id k` in `marker_dict`:

```
<Candidate_celltype>
{Candidate Roster from Step 1}
</Candidate_celltype>

<Input>
  <biological_context>
    {background}
  </biological_context>
  <Geneset>
    cluster {k} markers: {','.join(marker_dict[k][:15])}
  </Geneset>
  <Pathway>
{format pathway_per_cluster[k] as:
    - GO_BP: term1,term2,...
    - KEGG: term1,term2,...
or empty}
  </Pathway>
</Input>

<INSTRUCTIONS>
1. Context Analysis
   - Cell type plausibility (e.g. glial cells absent in blood)
   - Cell state (experimental condition, disease)
   - Sample realism (preparation contaminants, e.g. platelets in PBMC)

2. Marker-Based Analysis (HIGH priority for cell-type prediction)
   - Cell-type-specific markers
       - Broad lineage: e.g. PTPRC for immune
       - Narrow lineage: e.g. CD79A for B cell, ACTA2 for smooth muscle
       - Marker combinations: e.g. PPBP+PF4+CD9+KRT8 for CTC
   - Cell-state-specific markers (phenotype acquired with state change,
     e.g. fibroblasts/stellate gain ACTA2 when activated)

3. Pathway-Based Analysis (HIGH priority for cell-state prediction)
   - Cell-state pathways: e.g. p53 / HIF-1 for stress
   - Cell-type function: e.g. TCR signalling for T, BCR for B

4. Quality Control
   - Inclusion: strong type-specific markers + coherent pathways +
     context-appropriate
   - Exclusion: definitive negative markers, conflicting pathways,
     biologically implausible combos
   - Distinguish cell STATE from cell TYPE: don't confuse activation
     state with lineage
   - MUST review every entry in Candidate_celltype; propose a NEW
     celltype only if no roster entry fits
   - Validation: gold-standard markers NOT in this geneset that would
     confirm the call
</INSTRUCTIONS>

<Reminder>
Top DEGs are SELECTED — geneset is limited. Do NOT use absence of
classical markers as evidence against. Make reasonable inferential
extensions: TF regulation, gene interactions, metabolic features.
Prioritise broad lineage call FIRST for cluster {k}; only refine to
subtype when the roster shows multiple sub-states of the same lineage
and you have distinguishing evidence. Always tie reasoning back to
cluster {k} explicitly. Account for prep contaminants. Use the
standardised Cell Ontology label name (no CL ID).
</Reminder>

<Task>
Pick the THREE most likely cell types for cluster {k}.

Output Format (highest-confidence celltype first):

#### Celltype1: [CELL ONTOLOGY LABEL] (score: [SCORE])
[Cell state inferring]
**Key Markers**:
  - Cell-type-specific: [genes from this geneset]
  - Cell-state-specific: [genes from this geneset, if any]
**Evidence and Reasoning** (≥ 120 words, combine markers + pathway +
origin):
  - PRIMARY EVIDENCE
  - SECONDARY EVIDENCE
  - ADDITIONAL EVIDENCE
**Validation**: [gold-standard markers NOT in geneset]

#### Celltype2: ...
#### Celltype3: ...

### Novel Insights (≥ 100 words, combine markers + pathway + context)
- [NOTEWORTHY PATTERNS]
- [POTENTIAL NEW FINDINGS]
</Task>
```

## Step 3 prompt — Score the three candidates

In the same per-cluster chat thread:

```
<Scoring_Criteria_with_pathway>   ← use this if pathway block was non-empty
Marker Profile (60 pts) — common / classical = high score
  + Matching cell-type or state markers present:        max 45
  + Narrow markers of cell type / state present:        max 15
  - Markers shared with other candidate:                -10
  - Negative markers present:                           -30
Pathway Profile (20 pts)
  + Pathways match cell state:                          15
  + Pathways match cell type:                           5
  - Pathways shared with other candidate:               -10
  - Conflicting pathways:                               -20
Biological Context (20 pts)
  + Plausible cell type in context:                     10
  + Plausible cell state in context:                    10
  - Implausible cell type or state:                     -30
</Scoring_Criteria_with_pathway>

<Scoring_Criteria_without_pathway>   ← use this if pathway block was empty
Marker Profile (70 pts)
  + Matching cell-type or state markers present:        max 50
  + Narrow markers of cell type / state present:        max 20
  - Markers shared with other candidate:                -15
  - Negative markers present:                           -30
Biological Context (30 pts)
  + Plausible cell type in context:                     15
  + Plausible cell state in context:                    15
  - Implausible cell type or state:                     -30
</Scoring_Criteria_without_pathway>

<Reminder>
- Score each candidate INDEPENDENTLY of the others.
- Don't use absence of classical markers as basis for scoring.
- Negative markers = markers IMPOSSIBLE in this celltype (e.g. CD3 in
  B cell).
- Pan-lineage markers MATCH any member of the lineage but are NOT
  narrow markers (PTPRC = pan-leukocyte; matches B cell but is not a
  narrow B-cell marker).
- Give full points if classical / well-known markers strongly support
  the celltype or state.
- Score against the Candidate Roster — treat it as the authoritative
  list of cell types to evaluate.
</Reminder>

<Task>
Score each Cell Type Prediction of cluster {k} on the 100-point
criteria. Use the with-pathway rubric if pathway info was given,
otherwise the without-pathway rubric. Reason briefly per candidate
then return:

  {CELLTYPE1}: {SCORE}
  {CELLTYPE2}: {SCORE}
  {CELLTYPE3}: {SCORE}
</Task>
```

## Step 4 — write final labels (Python, after agent emits `final` dict)

The agent emits the per-cluster decision dict in chat. Then ONE Python
cell writes it back:

```python
final = {
    "0":  {"selected_celltype": "B cell",
           "confidence": "high",
           "reasoning": "...",
           "key_markers": ["MS4A1","CD79A","CD79B","BANK1","HLA-DRA"]},
    # ... one entry per cluster, agent-generated
}

labels = {clu: v["selected_celltype"] for clu, v in final.items()}
adata.obs["celltype_anno_ov"] = (
    adata.obs["leiden"].map(labels).astype("category")
)
adata.uns["celltype_anno_ov_decisions"] = final
adata.write_h5ad("outputs/<run>/annotated_free.h5ad")

import pandas as pd
rows = []
for cluster, v in final.items():
    rows.append({
        "cluster": cluster,
        "n_cells": int((adata.obs["leiden"] == cluster).sum()),
        "selected_celltype": v["selected_celltype"],
        "confidence": v["confidence"],
        "reasoning": v["reasoning"],
        "key_markers": ", ".join(v["key_markers"]),
        "top15_markers": ", ".join(marker_dict.get(cluster, [])[:15]),
    })
pd.DataFrame(rows).to_csv("outputs/<run>/celltype_anno_ov.csv", index=False)
```

## Subtype variant (Pattern 4 in SKILL.md)

When the user wants finer granularity for a single cell type, they
subcluster that population first, re-extract markers, then run:

```
<Input>
  <biological_context>
    {background}
  </biological_context>
  <Geneset>
    {format each sub-cluster's top markers as:
       geneset 0: gene1,gene2,...
       geneset 1: gene1,gene2,...
       ...}
  </Geneset>
</Input>

<Task>
Determine the cell SUBTYPE or STATE of {celltype}
for each geneset above.

INSTRUCTION:
1. Determine subtype from specific gene markers (provide evidence).
2. Consider biological_context — pick the most logical subtype.
3. Speculate cell state (stress, invasive, proliferative, dev stage,
   etc.) when consistent with markers.
</Task>

Output per subset:
  ### [geneset id] : [SUBTYPE NAME]
  ** gene marker**: [all markers supporting]
  ** subtype gene marker**: [markers specific to this subtype]
  **reason**: [why this subtype]
  **cell state**: [potential cell state]
```

## Check variant (Pattern 5 in SKILL.md)

To re-validate a label after writing:

```
<Task>
Decide whether the Gene_marker can characterise this Celltype within
the Biological_context.
</Task>

<INSTRUCTIONS>
1. Review whether the Celltype is reasonable given the geneset.
2. Account for pathway (if provided) and Biological_context.
3. If unreasonable, propose a corrected celltype with reason.
</INSTRUCTIONS>

<Input>
  <Celltype>
    {selected_celltype}
  </Celltype>
  <Gene_marker>
    {top markers used to make the call}
  </Gene_marker>
  <Pathway>
    {pathway or empty}
  </Pathway>
  <Biological_context>
    {background}
  </Biological_context>
</Input>

Output:
  ### [Input celltype]: [YES or NO]
  **reason**: [why reasonable / why not]

  ### [Corrected celltype if NO, else echo original]
  [Cell state inferring]
  **Key Markers**: ...
  **Evidence and Reasoning**: ...
  **Validation**: ...
```

## Note on implementation

The four-step structure (roster → top-3 → score → report), the 100-pt
rubric, and the subtype / check variants are this skill's own prompt
chain. OmicVerse provides the Python wrappers for every step
(`ov.single.get_celltype_marker`, `ov.bulk.geneset_enrichment`,
scanpy's `rank_genes_groups`); no external annotation library is
imported.
