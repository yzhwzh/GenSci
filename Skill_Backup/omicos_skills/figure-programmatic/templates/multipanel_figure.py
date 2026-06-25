"""Multi-panel figure (Fig 1 A/B/C/D layout).

Inputs:
    Whatever upstream analysis produced — adata for UMAP, df for bars, etc.
Output:
    figures/fig1.{pdf,svg}

Journal target: Cell double-column (174mm × ~120mm = 6.85" × 4.7").
"""

import string

import matplotlib.pyplot as plt
import numpy as np

# rcParams (truncated — see volcano_plot.py for full block)
plt.rcParams.update({
    "font.family":      "sans-serif",
    "font.sans-serif":  ["Arial", "Helvetica", "DejaVu Sans"],
    "font.size":        7,
    "axes.linewidth":   0.5,
    "pdf.fonttype":     42,
    "svg.fonttype":     "none",
})

# ── 2×2 grid at Cell double-col size ─────────────────────────────────
fig, axes = plt.subplots(2, 2, figsize=(6.85, 4.7))
fig.subplots_adjust(left=0.07, right=0.98, bottom=0.08, top=0.95,
                    wspace=0.30, hspace=0.40)

# Panel A — placeholder UMAP
ax = axes[0, 0]
n = 1000
x = np.random.randn(n) * 2
y = np.random.randn(n) * 2
labels = np.random.choice(["T cell", "B cell", "NK", "Mono"], n)
for lbl, c in zip(["T cell", "B cell", "NK", "Mono"],
                  ["#E69F00", "#56B4E9", "#009E73", "#D55E00"]):
    mask = labels == lbl
    ax.scatter(x[mask], y[mask], s=2, c=c, alpha=0.7,
               edgecolors="none", label=lbl)
ax.set_xlabel("UMAP-1"); ax.set_ylabel("UMAP-2")
ax.set_xticks([]); ax.set_yticks([])
ax.legend(loc="lower right", markerscale=3, frameon=False, fontsize=5)

# Panel B — placeholder bar plot
ax = axes[0, 1]
groups = ["Ctrl", "Drug"]
means  = [3.2, 5.7]
sems   = [0.4, 0.6]
ax.bar(groups, means, yerr=sems, capsize=2, color="#56B4E9",
       edgecolor="black", linewidth=0.5)
ax.set_ylabel("Marker expression (log)")
# significance bracket
y_top = max([m + s for m, s in zip(means, sems)]) * 1.10
ax.plot([0, 0, 1, 1],
        [y_top, y_top + 0.2, y_top + 0.2, y_top],
        lw=0.6, c="black")
ax.text(0.5, y_top + 0.25, "***", ha="center", va="bottom", fontsize=7)
ax.set_ylim(0, y_top * 1.3)

# Panel C — placeholder line plot (time-course)
ax = axes[1, 0]
t = np.linspace(0, 24, 49)
y1 = 2 + np.sin(t / 4) + np.random.randn(len(t)) * 0.1
y2 = 2 + 0.5 * np.sin(t / 4 + 1) + np.random.randn(len(t)) * 0.1
ax.plot(t, y1, c="#D55E00", lw=1.0, label="Treated")
ax.plot(t, y2, c="#0072B2", lw=1.0, label="Control")
ax.set_xlabel("Time (h)"); ax.set_ylabel("Expression (a.u.)")
ax.legend(frameon=False, fontsize=5)

# Panel D — placeholder heatmap
ax = axes[1, 1]
data = np.random.randn(12, 8)
im = ax.imshow(data, cmap="RdBu_r", aspect="auto", vmin=-3, vmax=3)
ax.set_xlabel("Sample"); ax.set_ylabel("Gene")
ax.set_xticks(range(8)); ax.set_yticks(range(12))
ax.set_xticklabels([f"S{i+1}" for i in range(8)], fontsize=5)
ax.set_yticklabels([f"G{i+1}" for i in range(12)], fontsize=5)
cb = fig.colorbar(im, ax=ax, fraction=0.04, pad=0.02)
cb.set_label("z-score", fontsize=6)
cb.ax.tick_params(labelsize=5)

# ── auto-label panels A/B/C/D ────────────────────────────────────────
for ax, label in zip(axes.flat, string.ascii_uppercase):
    ax.text(-0.15, 1.05, label, transform=ax.transAxes,
            fontsize=10, fontweight="bold", va="top", ha="right")

fig.savefig("figures/fig1.pdf", bbox_inches="tight", pad_inches=0.05)
fig.savefig("figures/fig1.svg", bbox_inches="tight", pad_inches=0.05)
plt.close(fig)
