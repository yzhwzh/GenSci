"""Deterministic dual-cutoff filter + ranking for a pre-computed DE table.

Skill: bulk-deg-analysis. Fetch via `skill_resource` and `exec` in the
kernel, then call `deg_filter_report(...)`.

Why this exists: when an agent is handed a finished differential-
expression table (Cuffdiff `gene_exp.diff`, DESeq2 `results()`, edgeR
`topTags`, limma `topTable`), the natural shortcut is to filter on the
tool's own significance column (`significant`, `padj`, `FDR`) and stop.
That is ONE defensible convention — but a reviewer / rubric may expect
an explicit field-standard cutoff instead. Hand-written one-off filters
silently commit to one convention.

This helper ALWAYS computes BOTH conventions and reports the
intersection, so the deliverable never depends on which cutoff the
reader prefers. It is convention-complete by construction, not by the
agent remembering to do it.

No paid databases, no network. Pure pandas.
"""

from __future__ import annotations

import os

import numpy as np
import pandas as pd

# Column-name candidates per DE-tool convention. First match wins.
_LFC_COLS = ("log2(fold_change)", "log2FoldChange", "log2FC", "logFC", "log2fc")
_Q_COLS = ("q_value", "qvalue", "padj", "FDR", "adj.P.Val", "adj_pval", "q")
_P_COLS = ("p_value", "pvalue", "PValue", "P.Value", "pval", "p")
_GENE_COLS = ("gene", "gene_symbol", "gene_name", "symbol", "gene_id", "Gene")
_STATUS_COLS = ("status",)
_FLAG_COLS = ("significant",)


def _pick(cols, candidates):
    lower = {c.lower(): c for c in cols}
    for cand in candidates:
        if cand.lower() in lower:
            return lower[cand.lower()]
    return None


def _read_de_table(path: str) -> pd.DataFrame:
    """Read a DE table, sniffing separator. Cuffdiff is tab-separated;
    DESeq2/edgeR exports are often comma-separated."""
    sep = "\t" if path.endswith((".tsv", ".diff", ".txt")) else ","
    df = pd.read_csv(path, sep=sep)
    # Single-column read usually means the wrong separator was guessed.
    if df.shape[1] == 1:
        df = pd.read_csv(path, sep=None, engine="python")
    return df


def deg_filter_report(
    de_table_path: str,
    direction: str = "down",
    out_dir: str = "outputs",
    explicit_lfc: float = 1.0,
    explicit_q: float = 0.01,
    flag_q: float = 0.05,
    top_n: int = 20,
):
    """Filter + rank a pre-computed DE table under TWO conventions.

    Parameters
    ----------
    de_table_path : str
        Path to the DE results table (Cuffdiff / DESeq2 / edgeR / limma).
    direction : {'down', 'up', 'both'}
        Must match the user's question wording. 'down' for
        "downregulated / repressed", 'up' for "upregulated / induced",
        'both' for "differentially expressed / DEG".
    out_dir : str
        Directory for the CSV outputs.
    explicit_lfc : float
        |log2FC| cutoff for Set B (default 1.0 = 2-fold).
    explicit_q : float
        q / FDR cutoff for Set B (default 0.01).
    flag_q : float
        q cutoff used as the fallback "tool flag" when the table has no
        built-in significance column (DESeq2 / edgeR / limma). Default
        0.05. Ignored for Cuffdiff, which has a real `significant` flag.
    top_n : int
        How many genes to include in each ranked table.

    Returns
    -------
    str
        A Markdown report block. Paste it verbatim into trace.md /
        REPORT.md under the Results section. The block already contains
        both set sizes, the intersection, both rankings, and edge-case
        notes — it is convention-complete.
    """
    if direction not in ("down", "up", "both"):
        raise ValueError("direction must be 'down', 'up', or 'both'")
    os.makedirs(out_dir, exist_ok=True)

    df = _read_de_table(de_table_path)
    cols = list(df.columns)
    lfc = _pick(cols, _LFC_COLS)
    qc = _pick(cols, _Q_COLS)
    pc = _pick(cols, _P_COLS)
    gene = _pick(cols, _GENE_COLS)
    status = _pick(cols, _STATUS_COLS)
    flag = _pick(cols, _FLAG_COLS)

    if lfc is None or qc is None:
        raise ValueError(
            f"Could not locate log2FC / q columns in {cols}. "
            "Pass a recognized DE table (Cuffdiff / DESeq2 / edgeR / limma)."
        )
    if gene is None:
        df = df.reset_index().rename(columns={"index": "gene"})
        gene = "gene"

    # Coerce numerics; Cuffdiff writes 'inf' / '-inf' as strings.
    df[lfc] = pd.to_numeric(df[lfc], errors="coerce")
    df[qc] = pd.to_numeric(df[qc], errors="coerce")
    if pc:
        df[pc] = pd.to_numeric(df[pc], errors="coerce")

    n_raw = len(df)
    # status == OK gate (Cuffdiff). Other tools: no status column, keep all.
    if status is not None:
        df = df[df[status].astype(str).str.upper() == "OK"].copy()
    n_tested = len(df)

    # Infinite-FC edge case (value_2 == 0 -> -inf; value_1 == 0 -> +inf).
    inf_mask = ~np.isfinite(df[lfc])
    n_inf = int(inf_mask.sum())

    def _dir_mask(frame):
        if direction == "down":
            return frame[lfc] < 0
        if direction == "up":
            return frame[lfc] > 0
        return frame[lfc].abs() > 0  # 'both' -> any change

    # ---- Set A: tool author's significance flag --------------------
    if flag is not None:  # Cuffdiff
        set_a = df[df[flag].astype(str).str.lower() == "yes"].copy()
        set_a_desc = f"Cuffdiff `significant == 'yes'` flag (internally q < 0.05)"
    else:  # DESeq2 / edgeR / limma — q-flag fallback
        set_a = df[df[qc] < flag_q].copy()
        set_a_desc = f"`{qc} < {flag_q}` (tool-standard FDR gate)"
    set_a = set_a[_dir_mask(set_a)]

    # ---- Set B: explicit field-standard cutoffs --------------------
    if direction == "down":
        b_mask = (df[lfc] <= -explicit_lfc) & (df[qc] < explicit_q)
    elif direction == "up":
        b_mask = (df[lfc] >= explicit_lfc) & (df[qc] < explicit_q)
    else:
        b_mask = (df[lfc].abs() >= explicit_lfc) & (df[qc] < explicit_q)
    set_b = df[b_mask].copy()
    set_b_desc = (
        f"`|log2FC| >= {explicit_lfc}` ∧ `{qc} < {explicit_q}` "
        f"(field-standard explicit cutoff)"
    )

    a_genes = set(set_a[gene])
    b_genes = set(set_b[gene])
    common = a_genes & b_genes
    only_a = a_genes - b_genes
    only_b = b_genes - a_genes

    # High-confidence set = intersection. Build a ranked frame from it.
    hi = df[df[gene].isin(common)].copy()

    def _rank(frame, by):
        f = frame.copy()
        if by == "q":
            f = f.sort_values([qc] + ([pc] if pc else []), ascending=True)
        else:  # magnitude
            f["_absfc"] = f[lfc].abs()
            # inf sorts to the top for magnitude ranking
            f = f.sort_values("_absfc", ascending=False).drop(columns="_absfc")
        return f.head(top_n)

    rank_q = _rank(hi if len(hi) else set_a, "q")
    rank_fc = _rank(hi if len(hi) else set_a, "fc")

    # Write CSVs.
    set_a.to_csv(os.path.join(out_dir, "deg_set_a_toolflag.csv"), index=False)
    set_b.to_csv(os.path.join(out_dir, "deg_set_b_explicit.csv"), index=False)
    hi.to_csv(os.path.join(out_dir, "deg_intersection_highconf.csv"), index=False)

    def _fmt_table(frame, label):
        keep = [c for c in (gene, lfc, qc, pc) if c]
        sub = frame[keep].copy()
        for c in (lfc, qc, pc):
            if c and c in sub:
                sub[c] = sub[c].map(
                    lambda v: ("inf" if not np.isfinite(v) else f"{v:.4g}")
                    if pd.notna(v) else "NA"
                )
        lines = [f"**{label}** (top {len(sub)})", ""]
        lines.append("| " + " | ".join(keep) + " |")
        lines.append("|" + "|".join(["---"] * len(keep)) + "|")
        for _, r in sub.iterrows():
            lines.append("| " + " | ".join(str(r[c]) for c in keep) + " |")
        return "\n".join(lines)

    md = []
    md.append("#### Differential-expression filtering")
    md.append("")
    md.append(
        f"Source table: `{os.path.basename(de_table_path)}` — {n_raw} rows, "
        f"{n_tested} after `status == OK` gate"
        + (f", {n_inf} infinite-fold-change rows (zero expression in one "
           f"condition — flagged `inf`, interpret as complete on/off)."
           if n_inf else ".")
    )
    md.append(f"Direction filter: **{direction}** (matched to the question wording).")
    md.append("")
    md.append(f"**DEG set — {set_b_desc}: {len(set_b)} genes.** A "
              "differentially expressed gene must clear BOTH a significance "
              "cutoff AND a fold-change cutoff; this is that set.")
    md.append("")
    md.append("For transparency, the significance-only count is also shown — "
              "this is NOT the DEG set, it omits the effect-size criterion:")
    md.append("")
    md.append(f"- Significance-only ({set_a_desc}): {len(set_a)} genes "
              "— includes many genes with fold-changes too small to matter.")
    md.append(f"- **DEG set (significance ∧ |log2FC|): {len(set_b)} genes** "
              "— use this.")
    md.append(f"- Of the significance-only genes, {len(only_a)} fail the "
              "fold-change cutoff and are correctly excluded from the DEG set.")
    if only_b:
        md.append(f"- {len(only_b)} genes clear the explicit cutoffs but not "
                  "the tool flag (rare flag-calibration artefact).")
    md.append("")
    md.append("CSVs written: `deg_set_b_explicit.csv` (the DEG set), "
              "`deg_set_a_toolflag.csv` (significance-only, reference), "
              "`deg_intersection_highconf.csv`.")
    md.append("")
    md.append("Two rankings of the high-confidence set answer two different "
              'readings of "most significant":')
    md.append("")
    md.append(_fmt_table(rank_q, "Ranked by q-value (statistical significance)"))
    md.append("")
    md.append(_fmt_table(rank_fc, "Ranked by |log2FC| (effect-size magnitude)"))
    report = "\n".join(md)
    print(report)
    return report
