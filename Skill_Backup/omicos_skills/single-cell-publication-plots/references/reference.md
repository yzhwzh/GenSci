# Reference — Publication-quality single-cell figures

Copy-paste recipes. Pair with `SKILL.md` for the rationale.

## Style preamble — drop in once per session

```python
import omicverse as ov
import matplotlib.pyplot as plt
from matplotlib import patheffects

ov.style(font_path='Arial')

def set_publication_style(fontsize=12):
    plt.rcParams['figure.dpi']     = 80
    plt.rcParams['savefig.dpi']    = 300
    plt.rcParams['font.size']      = fontsize
    plt.rcParams['axes.labelsize'] = fontsize
    plt.rcParams['axes.titlesize'] = fontsize + 1
    plt.rcParams['xtick.labelsize'] = fontsize - 1
    plt.rcParams['ytick.labelsize'] = fontsize - 1
    plt.rcParams['legend.fontsize'] = fontsize - 1
    plt.rcParams['pdf.fonttype'] = 42
    plt.rcParams['ps.fonttype']  = 42

def save_figure_pair(stem):
    plt.savefig(f'{stem}.png', dpi=300, bbox_inches='tight')
    plt.savefig(f'{stem}.svg')

set_publication_style(fontsize=13)
```

## Build the stable cell-type palette once

```python
categories = list(adata.obs['cell_type'].astype('category').cat.categories)
palette    = ov.pl.sc_color[8:] + ov.pl.red_color + ov.pl.orange_color + ov.pl.sc_color
color_dict = {k: palette[i] for i, k in enumerate(categories)}
```

If neighbours clash on the embedding:

```python
optim_palette = ov.pl.optim_palette(adata, basis='X_umap', colors='clusters')
# then pass palette=optim_palette to ov.pl.embedding
```

After the first `ov.pl.embedding(..., color='clusters')`, rebuild from saved colors:

```python
color_dict = dict(zip(
    adata.obs['clusters'].cat.categories,
    adata.uns['clusters_colors'],
))
```

## Categorical embedding (no legend; labels via embedding_adjust)

```python
fig, ax = plt.subplots(figsize=(4, 4))
ov.pl.embedding(
    adata, basis='X_umap', color='cell_type',
    palette=color_dict, frameon='small',
    legend_loc=None, show=False, ax=ax,
)
ov.pl.embedding_adjust(
    adata, groupby='cell_type', basis='X_umap', ax=ax,
    adjust_kwargs=dict(arrowprops=dict(arrowstyle='-', color='black')),
    text_kwargs=dict(
        fontsize=12, weight='bold',
        path_effects=[patheffects.withStroke(linewidth=2, foreground='w')],
    ),
)
save_figure_pair('figures/embedding_celltype')
```

## Continuous embedding — one gene

```python
fig, ax = plt.subplots(figsize=(4, 4))
ov.pl.umap(
    adata, color='CD3D',
    cmap='Reds', vmax='p99.2',
    frameon='small', show=False, ax=ax,
)
save_figure_pair('figures/embedding_CD3D')
```

## Highlight a region — convex hull

```python
fig, ax = plt.subplots(figsize=(4, 4))
ov.pl.embedding(adata, basis='X_umap', color=['clusters'],
                frameon='small', show=False, ax=ax)
ov.pl.ConvexHull(adata, basis='X_umap',
                 cluster_key='clusters',
                 hull_cluster='Granule mature', ax=ax)
```

## Highlight a region — KDE contour

```python
ov.pl.contour(
    ax=ax, adata=adata,
    groupby='clusters',
    clusters=['Granule immature', 'Granule mature'],
    basis='X_umap',
    contour_threshold=0.1,
    colors='#000000', linestyles='dashed',
)
```

## UMAP + cell-type count panel

```python
fig, (ax1, ax2) = ov.pl.embedding_celltype(
    adata, figsize=(7, 4),
    basis='X_umap',
    celltype_key='clusters',
    title='            Cell type',
    celltype_range=(1, 10),
    embedding_range=(4, 10),
)
```

## Cluster density overlay

```python
ov.pl.embedding_density(
    adata, basis='X_umap',
    groupby='clusters',
    target_clusters='Granule mature',
    frameon='small',
    cmap='RdBu_r', alpha=0.8, show=False,
)
```

## Gene density + quantile contours

```python
ov.pl.calculate_gene_density(
    adata, features=['Sox4'],
    basis='X_umap', dims=(0, 1),
    adjust=0.2, min_expr=0.01,
)
ax = ov.pl.embedding(
    adata, basis='X_umap',
    color=['density_Sox4'],
    frameon='small', vmax='p99.2', show=False,
)
ov.pl.add_density_contour(
    ax,
    embeddings=adata[adata.obs['density_Sox4'] > 0.03].obsm['X_umap'][:, :2],
    weights=adata[adata.obs['density_Sox4'] > 0.03].obs['density_Sox4'].to_numpy(),
    levels='quantile', n_quantiles=4,
    bw_adjust=0.25, fill=False, linewidth=1.0,
    cmap_contour='Greys', zorder=10,
)
```

## Cell-type composition

```python
# Composition per age group
fig, ax = plt.subplots(figsize=(1.5, 4))
ov.pl.cellproportion(adata=adata,
                     celltype_clusters='clusters',
                     groupby='age(days)',
                     legend=True, ax=ax)

# Age composition within selected clusters
fig, ax = plt.subplots(figsize=(2, 2))
ov.pl.cellproportion(adata=adata,
                     celltype_clusters='age(days)',
                     groupby='clusters',
                     groupby_li=['nIPC', 'Granule immature', 'Granule mature'],
                     legend=True, ax=ax)

# Stacked area variant
fig, ax = plt.subplots(figsize=(2, 2))
ov.pl.cellstackarea(adata=adata,
                    celltype_clusters='age(days)',
                    groupby='clusters',
                    groupby_li=['nIPC', 'Granule immature', 'Granule mature'],
                    legend=True, ax=ax)
```

## Dotplot — marker-genes-by-cluster dict

```python
marker_genes_dict = {
    'Granule immature': ['Sepw1', 'Camk2b', 'Cnih2'],
    'Granule mature':   ['Malat1', 'Rasl10a', 'Ppp3ca'],
    'Neuroblast':       ['Igfbpl1', 'Tubb2b', 'Tubb5'],
}
ov.pl.dotplot(
    adata, marker_genes_dict,
    groupby='clusters',
    cmap='RdBu_r', standard_scale='var',
)
```

## Violin with explicit comparisons

```python
ov.pl.violin(
    adata, keys='Sox4', groupby='clusters',
    figsize=(8, 3), rotation=90,
    alternating_background=True, add_box=True,
    use_group_colors_background=True,
    comparisons=[
        ('Neuroblast', 'OL'),
        ('Mossy',      'Cck-Tox'),
        ('nIPC',       'OL'),
    ],
    verbose=False,
)
```

## Bardot + manual p-values

```python
ov.single.geneset_aucell(
    adata, geneset_name='Sox',
    geneset=['Sox17', 'Sox4', 'Sox7', 'Sox18', 'Sox5'],
)

fig, ax = plt.subplots(figsize=(6, 2))
ov.pl.bardotplot(
    adata, groupby='clusters', color='Sox_aucell',
    figsize=(6, 2), ax=ax, ylabel='Expression',
    bar_kwargs    ={'alpha': 0.5, 'linewidth': 2, 'width': 0.6, 'capsize': 4},
    scatter_kwargs={'alpha': 0.8, 's': 10, 'marker': 'o'},
)
ov.pl.add_palue(
    ax, line_x1=3, line_x2=4, line_y=0.1,
    text_y=0.02, text=f'$p={round(0.001, 3)}$',
    fontsize=11, fontcolor='#000000',
    horizontalalignment='center',
)
```

## Boxplot + jitter + Kruskal–Wallis

```python
import pandas as pd

ov.pl.single_group_boxplot(
    adata,
    groupby='clusters', color='Sox_aucell',
    type_color_dict=dict(zip(
        pd.Categorical(adata.obs['clusters']).categories,
        adata.uns['clusters_colors'],
    )),
    x_ticks_plot=True, figsize=(5, 2),
    kruskal_test=True,
    ylabel='Sox_aucell', legend_plot=False,
    title='Expression',
    scatter_kwargs={'alpha': 0.8, 's': 10, 'marker': 'o'},
    point_number=15, sort=False, save=False,
)
plt.grid(False)
plt.xticks(rotation=90, fontsize=12)
```

## Beautiful UMAP composition

```python
fig, ax = plt.subplots(figsize=(6, 6))
ov.pl.embedding(
    adata, basis='X_umap', color=['clusters'],
    size=100, title='', show=False,
    legend_loc=None, add_outline=False,
    frameon='small', ax=ax,
)

contour_groups = [
    (['Granule immature', 'Granule mature'], '#08306b'),
    (['Radial Glia-like', 'Astrocytes'],     '#3ba458'),
    (['OL', 'OPC'],                          '#fc8a6a'),
    (['nIPC', 'Neuroblast'],                 '#79b5d9'),
]
for clusters, color in contour_groups:
    ov.pl.contour(
        ax=ax, adata=adata, groupby='clusters',
        clusters=clusters, basis='X_umap',
        contour_threshold=0.1,
        colors=color, linestyles='dashed', linewidths=2,
    )

color_dict = dict(zip(
    adata.obs['clusters'].cat.categories,
    adata.uns['clusters_colors'],
))
all_celltypes = list(adata.obs['clusters'].unique())
for ct, text_color in color_dict.items():
    ov.pl.embedding_adjust(
        adata, groupby='clusters',
        exclude=set(all_celltypes) - {ct},
        basis='X_umap', ax=ax,
        adjust_kwargs=dict(arrowprops=dict(arrowstyle='-', color='black')),
        text_kwargs=dict(
            fontsize=14, weight='normal', color=text_color,
            path_effects=[patheffects.withStroke(linewidth=1, foreground='w')],
        ),
    )
save_figure_pair('figures/umap_publication')
```

## Spatial segmentation panel

```python
import squidpy as sq

sq.pl.spatial_segment(
    adata, color='cell_type', palette=color_dict,
    library_key='fov', library_id='1',
    seg_cell_id='cell_ID',
    img=False, figsize=(4, 4), dpi=300,
    legend_loc=None, frameon='small', show=False,
)
save_figure_pair('figures/spatial_segment')
```
