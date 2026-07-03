# GenSci Skill System — Complete Table

**25 skills** (9 Tool + 16 Reference) · Updated 2026-07-01

## Tool Skills (LLM 可直接调用)

| Skill | Category | Description | Key Params |
|-------|----------|-------------|------------|
| `get_data_summary` | Core Analysis | Dataset summary: cells, genes, cell types, groups | `real_path` |
| `expression_plot` | Core Analysis | Gene expression viz: boxplot (per-sample), barplot, grouped_bar | `real_path`, `gene` |
| `find_marker_genes` | Core Analysis | Marker genes per cell type (COSG/Wilcoxon) | `real_path` |
| `find_related_genes` | Core Analysis | Single gene → correlation table; 2+ genes → Venn/UpSet | `real_path` |
| `statistical_analysis` | Utility | t-test, Mann-Whitney U, ANOVA, correlation on obs/gene expression | `real_path` |
| `export_tables` | Utility | Export cell counts, expression, DEG to CSV | `real_path` |
| `execute_python` | Code Execution | Run arbitrary Python in OmicVerse conda (`_rp` + `adata` pre-loaded) | `real_path`, `code` |
| `web_search` | Web & Info | Multi-source: EuropePMC + Crossref + arXiv (lit.) / DuckDuckGo (web) | `query` |
| `gene_info` | Web & Info | MyGene.info lookup: function, summary, pathways | `genes` |

## Reference Skills (LLM 读取 SKILL.md，通过 execute_python 执行)

| Skill | Category | Description | scripts/ |
|-------|----------|-------------|----------|
| `aucell_pathway_scoring` | OmicClaw | AUCell, metacell DEG, scDrug, SCENIC, cNMF, NOCD | ✓ |
| `cell_communication` | OmicClaw | CellPhoneDB v5 cell-cell communication | ✓ |
| `pathway_enrichment` | OmicClaw | GSEA with GO/KEGG/Reactome | ✓ |
| `gene_regulatory_network` | OmicClaw | SCENIC GRN: RegDiffusion, cisTarget, AUCell, RSS | ✓ |
| `gene_annotation` | OmicClaw | BioContext: UniProt, AlphaFold, STRING, Reactome, GO, PubMed | ✓ |
| `cell_type_proportions_dct` | OmicClaw | DCT cell type proportion analysis | ✓ |
| `trajectory_inference` | Downstream | PAGA, Palantir, VIA, RNA velocity | ✓ |
| `subcluster_annotation` | Downstream | Sub-cluster re-annotation with cell type markers | ✓ |
| `perturbation_analysis` | Downstream | In-silico KO/overexpression via high-/low-expressing cells | ✓ |
| `cell_fate_analysis` | Downstream | CellFateGenie: adaptive threshold regression, Mellon density | ✓ |
| `multiomics_integration` | Downstream | MOFA, GLUE, SIMBA, TOSICA, Seurat v5 integration | ✓ |
| `foundation_model` | Utility | scGPT, Geneformer, UCE, CellPLM via `ov.fm` | ✗ |
| `custom_visualization` | Utility | OV plotting: volcano, venn, dotplot, convex hull, etc. | ✗ |
| `protein_interaction` | Utility | STRING PPI via pyPPI | ✗ |
| `differential_expression` | Reference | DEG between two groups via OmicVerse | ✓ |
| `single-annotation` | Reference | SCSA, MetaTiME, CellVote, CellMatch, GPTAnno | ✗ |

## Architecture

```
server/skills/
├── __init__.py          # Auto-discovers skill dirs, registers @register_skill functions
├── _base.py             # Shared helpers: _read_adata(), _img_to_base64(), _ensure_log1p()
├── <skill_name>/        # Each skill = one directory
│   ├── __init__.py      # (optional) @register_skill decorated function
│   ├── SKILL.md         # (optional) LLM-readable reference doc
│   ├── scripts/         # (optional) Example/reference Python scripts
│   ├── references/      # (optional) Reference materials
│   └── assets/          # (optional) Static assets
└── ... 25 skill directories
```

## Cardinal Rules (from previous bugs)

1. **@register_skill 必须紧贴被注册的函数** — helper 函数必须放在前面，decorator 不能放错位置
2. **Tool 必须有 real_path ParamDef** 如果函数需要 `real_path`，否则 `_execute_tool()` 无法注入
3. **Reference skills 无 params** — LLM 通过 execute_python 调用，不需要 ParamDef
4. **插件模式** — 只有 SKILL.md 没有 `__init__.py` 的目录自动显示为 "Reference Skills"
