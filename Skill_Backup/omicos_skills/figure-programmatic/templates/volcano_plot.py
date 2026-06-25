"""Volcano plot for differential expression results.

Inputs:
    DataFrame with columns: gene, log2FC, padj
Output:
    figures/fig_volcano.{pdf,svg}

Journal target: Nature single-column (89mm wide).
"""

import string

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# ── journal-conformant rcParams (at top, before any plotting) ─────────
plt.rcParams.update({
    "font.family":      "sans-serif",
    "font.sans-serif":  ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size":        7,
    "axes.titlesize":   8,
    "axes.labelsize":   7,
    "xtick.labelsize":  6,
    "ytick.labelsize":  6,
    "legend.fontsize":  6,
    "figure.dpi":       300,
    "savefig.dpi":      300,
    "axes.linewidth":   0.5,
    "lines.linewidth":  0.7,
    "pdf.fonttype":     42,
    "svg.fonttype":     "none",
})

OKABE_ITO_RED  = "#D55E00"   # CB-safe "up"
OKABE_ITO_BLUE = "#0072B2"   # CB-safe "down"
NS_GRAY        = "#999999"

# ── load data (replace with real path) ────────────────────────────────
# df = pd.read_csv("data/deg_results.csv")
df = pd.DataFrame({
    "gene":   [f"GENE{i}" for i in range(2000)],
    "log2FC": np.random.normal(0, 1.5, 2000),
    "padj":   np.power(10, -np.abs(np.random.normal(0, 4, 2000))),
})
df["nlog10p"] = -np.log10(df["padj"])

# significance gates
LFC_THRESHOLD  = 1.0
PADJ_THRESHOLD = 0.05

up   = (df["log2FC"] >  LFC_THRESHOLD) & (df["padj"] < PADJ_THRESHOLD)
down = (df["log2FC"] < -LFC_THRESHOLD) & (df["padj"] < PADJ_THRESHOLD)
ns   = ~(up | down)

# ── plot — Nature single-col size: 89mm × ~67mm (3.5" × 2.6") ─────────
fig, ax = plt.subplots(figsize=(3.5, 2.6))

ax.scatter(df.loc[ns,   "log2FC"], df.loc[ns,   "nlog10p"],
           s=2, c=NS_GRAY,        alpha=0.4, edgecolors="none", label="NS")
ax.scatter(df.loc[up,   "log2FC"], df.loc[up,   "nlog10p"],
           s=3, c=OKABE_ITO_RED,  alpha=0.8, edgecolors="none",
           label=f"Up ({up.sum()})")
ax.scatter(df.loc[down, "log2FC"], df.loc[down, "nlog10p"],
           s=3, c=OKABE_ITO_BLUE, alpha=0.8, edgecolors="none",
           label=f"Down ({down.sum()})")

# threshold lines
ax.axhline(-np.log10(PADJ_THRESHOLD), ls="--", c="black", lw=0.4)
ax.axvline( LFC_THRESHOLD,           ls="--", c="black", lw=0.4)
ax.axvline(-LFC_THRESHOLD,           ls="--", c="black", lw=0.4)

# label top-N most-significant up + down genes
top_up   = df.loc[up].nlargest(5,  "nlog10p")
top_down = df.loc[down].nlargest(5, "nlog10p")
for _, row in pd.concat([top_up, top_down]).iterrows():
    ax.annotate(row["gene"], xy=(row["log2FC"], row["nlog10p"]),
                xytext=(2, 2), textcoords="offset points",
                fontsize=5, fontstyle="italic")

ax.set_xlabel(r"$\log_2$ fold change")
ax.set_ylabel(r"$-\log_{10}$ adjusted $p$")
ax.legend(loc="upper right", frameon=False, markerscale=2)

# tighten layout, save
fig.savefig("figures/fig_volcano.pdf", bbox_inches="tight", pad_inches=0.05)
fig.savefig("figures/fig_volcano.svg", bbox_inches="tight", pad_inches=0.05)
plt.close(fig)
