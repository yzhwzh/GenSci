# Reference — `ov.single.ev`

The `uns['ev']` schema, the platform / `value_type` matrix, the
MISEV2023 marker categories, and per-function behaviour for the
OmicVerse single-EV proteomics module.

## What single-EV proteomics is

Extracellular vesicles (EVs) — exosomes, microvesicles — carry a
protein cargo that reports their cell of origin and functional state.
**Bulk** EV proteomics measures the average protein content of a
preparation containing millions of vesicles; it cannot tell whether
two markers sit on the *same* vesicle or on two different
subpopulations. **Single-EV** proteomics measures one vesicle at a
time, so each row of the matrix is one EV and the analysis recovers:

- **subpopulation heterogeneity** — distinct EV types a bulk average
  blends together;
- **per-vesicle co-expression** — which proteins physically co-occur
  on the same vesicle (the colocalization / combination analysis);
- **preparation purity** — the fraction of "EVs" that are actually
  lipoprotein / albumin / organelle contaminants.

`ov.single.ev` is the OmicVerse module for this analysis. It is a
*single-cell-style* workflow — observations are EVs instead of cells —
so it reuses the generic `ov.pp.*` numerics and adds an EV-specific
layer on top.

## Platforms and `value_type`

The measurement type is recorded in `adata.uns['ev']['value_type']`
and `adata.uns['ev']['assay']`, set by the platform reader:

| platform | reader | `value_type` | measurement |
|---|---|---|---|
| Proximity Barcoding Assay (PBA) | `read_pba` | `count` | sequencing molecule-tag counts per protein per EV |
| ExoView / single-EV imaging | `read_exoview` | `intensity` | per-spot fluorescence intensity per marker |
| Simoa digital / droplet digital | `read_digital_ev` | `binary` | protein present / absent per EV |
| flow cytometry (`.fcs`) | `read_fcs` | intensity-like | per-event marker intensities |
| NanoFCM nano-flow | `read_nanofcm` | intensity-like | per-event marker intensities + particle size |
| generic table | `read_ev_matrix` | set by you | whatever the table holds |

`value_type` is not cosmetic. It changes:

- **positivity threshold** — a `count` of ≥1, an `intensity` above an
  isotype floor, a `binary` 1.
- **normalization** — `normalize(method='auto')` picks a CLR-style
  per-vesicle transform for `count`, a log transform for `intensity`,
  and leaves `binary` essentially as-is.
- **colocalization / combination tests** — co-occurrence is defined
  by the `value_type`-appropriate threshold.

When you load a generic table with `read_ev_matrix`, pass
`value_type=` explicitly — it cannot be inferred from the numbers.

## The `uns['ev']` record

The module keeps all EV-level metadata under `adata.uns['ev']`:

| key | written by | content |
|---|---|---|
| `value_type` | the reader | `'count'` / `'intensity'` / `'binary'` |
| `assay` | the reader | platform / assay name |
| `qc` | `qc` | `n_ev_in`, `n_ev_out`, `n_ev_removed`, `n_proteins_in`, `n_proteins_out`, `high_signal_cut` |
| `contaminant` | `contaminant_score` | `purity`, `markers_found`, per-marker scores |
| `normalize` | `normalize` | `method` actually applied |

`refresh_ev_metrics(adata)` recomputes the derived per-EV columns
(`n_proteins`, total signal) after a manual subset or edit.

Per-EV columns land in `obs`: `n_proteins` (detected-protein count —
the stratification variable), the total-signal column, `flowsom`,
`leiden`, `ev_subtype`, `tissue_of_origin`. Per-protein labels land in
`var`: `misev_category`.

## MISEV2023 marker categories

`misev_markers()` returns the MISEV2023 ("Minimal Information for
Studies of Extracellular Vesicles") panel as a dict of five
categories; `classify_markers` labels every protein in `var` by the
category it falls in (`var['misev_category']`):

| category | role | examples |
|---|---|---|
| `transmembrane` | EV-positive — transmembrane / GPI-anchored markers | CD9, CD63, CD81, CD82, CD37 |
| `cytosolic` | EV-positive — cytosolic proteins recovered in EVs | TSG101, PDCD6IP (ALIX), SDCBP, CHMP4A/B |
| `contaminant` | non-EV co-isolated contaminants | APOA1/2, APOB, APOC3, APOE (lipoproteins) |
| `organelle` | intracellular / organelle — should be depleted in EVs | CANX, HSPA5, GOLGA2, CYCS, TOMM20 |
| `functional` | functional / cell-of-origin cargo | EPCAM, ERBB2, EGFR, MET, MUC1 |

A real EV preparation is enriched for `transmembrane` + `cytosolic`
and depleted for `organelle`. `classify_markers` resolves
antibody-suffixed names (`CD63_C` → `CD63`) before matching — this is
why you must not exact-match category panels against `var_names`
yourself.

## Per-function notes

### QC — `qc`, `detect_doublets`

`qc` filters EVs (`min_proteins`, `min_total_signal`, `min_ev_count`,
`min_ev_frac` — protein must be seen on a minimum fraction of EVs) and
flags **high-signal doublets** (EVs with total signal far above the
MAD-based cut — two vesicles in one droplet / spot). With
`cap_high_signal=True` it winsorizes rather than drops. `min_proteins`
is the key knob: `min_proteins=2` is the standard analysis QC;
`min_proteins=1` is a deliberately permissive setting used only to
recover the 1-protein stratum for the detected-protein figure.
`detect_doublets` is the explicit MAD-based doublet pass.

### Contamination — `contaminant_score`, `subtract_isotype`, `purity_report`

`contaminant_score` scores each EV against lipoprotein / albumin /
organelle marker sets and writes `uns['ev']['contaminant']` with the
overall `purity`. `subtract_isotype` (imaging platforms) subtracts the
isotype-control background — run it **before** `contaminant_score` and
`normalize` on intensity data. `purity_report` summarizes purity,
optionally per group.

### Normalization — `normalize`

`method='auto'` chooses the per-vesicle transform from `value_type`
(CLR-style for `count`, log for `intensity`). A per-vesicle transform
matters because total captured signal varies vesicle to vesicle —
exactly like per-cell library size in scRNA. `size_factor=True` adds
an explicit per-EV size-factor step.

### Clustering — `flowsom`

`flowsom` is a self-organizing-map clustering (the cytometry standard,
appropriate for the low-dimensional protein panels of EV data): it
trains a `grid` SOM for `n_epochs`, then meta-clusters the SOM nodes
to `n_clusters` with hierarchical `linkage`. Deterministic given
`random_state`. Writes `obs['flowsom']`. `ov.pp.leiden` is the
graph-community alternative; run both for a cross-check.

### Annotation — `annotate_ev_subtype`, `tissue_of_origin`

`annotate_ev_subtype` assigns each EV a tetraspanin subtype from the
CD9 / CD63 / CD81 (or a custom `tetraspanins=`) positivity pattern →
`obs['ev_subtype']`. `tissue_of_origin` scores EVs against
tissue-specific marker sets → `obs['tissue_of_origin']`.

### Co-expression — `colocalization`, `protein_combinations`, `coexpression_network`

`colocalization` tests whether protein pairs (up to `max_order`)
co-occur on the same EV more than expected, returning Jaccard,
odds-ratio, observed/expected and a Fisher `padj`. `colocalization_plot`
renders the matrix. `protein_combinations` enumerates named
multi-protein combinations; with `condition_key=` and a `reference=`
group it returns **DEPCs** — differentially expressed protein
combinations between sources (PBA Fig. 5a). `coexpression_network`
turns the colocalization result into a weighted protein graph.

### Differential — `differential_abundance`, `differential_subpopulation`, pseudobulk

`differential_abundance` tests each protein between two conditions
(per-EV). `differential_subpopulation` tests whether a
**subpopulation's frequency** shifts between conditions, with
`sample_key=` so the test respects sample-level replication.
`pseudobulk` aggregates per-EV signal to a `sample × protein` matrix
(`mode='sum'` / `'mean'`); `pseudobulk_de` runs a moderated-t test on
it — use this path when the unit of replication is the sample.

## Datasets

- `ov.datasets.ev_pba()` — real PBA single-EV proteomic dataset
  (sequencing-count); the acceptance / tutorial vehicle, reproduces
  the PBA paper (Wu et al. 2019) Fig. 4a / 4b / 5a.
- `ov.datasets.ev_masev()` — a MASEV-style single-EV dataset.
- `ov.datasets.ev_marker_reference()` — a Vesiclepedia / ExoCarta EV
  marker reference table for `marker_enrichment`.

`simulate_ev(...)` generates a synthetic per-EV matrix (any
`value_type`, with subpopulations and a contaminant fraction) for
smoke tests when real data is not at hand.
