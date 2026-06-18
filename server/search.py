#!/usr/bin/env python3
"""Search functionality across datasets."""

import sys
from pathlib import Path

import anndata

from config import OBS_COLUMNS
from scanner import datasets, datasets_lock
from caches import LRUCache


# Cache for gene names: key = (str(real_path), mtime), value = set of gene names
_gene_cache = LRUCache(max_size=500)


def _get_genes(real_path: Path, mtime: float) -> set:
    """Read and cache gene names (var_names) from an .h5ad file."""
    key = (str(real_path), mtime)
    cached = _gene_cache.get(key)
    if cached is not None:
        return cached
    try:
        adata = anndata.read_h5ad(str(real_path), backed='r')
        genes = set(adata.var_names)
        adata.file.close()
        _gene_cache.set(key, genes)
        return genes
    except Exception as e:
        print(f'[GenSci] Error reading genes from {real_path}: {e}', file=sys.stderr)
        return set()


def _search_datasets(query: str) -> list[dict]:
    """Search across all datasets for matching genes, diseases, cell types, etc."""
    q = query.strip().lower()
    if not q:
        return []

    with datasets_lock:
        all_ds = datasets[:]

    results = []
    seen = set()

    for ds in all_ds:
        real_path = Path(ds['real_path']) if ds.get('real_path') else None
        mtime = real_path.stat().st_mtime if real_path and real_path.exists() else 0
        matches = []

        # 1. Match disease (directory name)
        if q in ds.get('disease', '').lower():
            matches.append(('disease', ds['disease']))

        # 2. Match PMID
        if q in ds.get('pmid', '').lower():
            matches.append(('pmid', ds['pmid']))

        # 3. Match tissue
        if q in ds.get('tissue', '').lower():
            matches.append(('tissue', ds['tissue']))

        # 4. Match tissue_obs (sample type)
        tobs = ds.get('tissue_obs', '')
        if tobs and q in tobs.lower():
            matches.append(('sample_type', tobs))

        # 5. Match CellType names
        if 'CellType' in OBS_COLUMNS and real_path and mtime:
            try:
                adata = anndata.read_h5ad(str(real_path), backed='r')
                if 'CellType' in adata.obs.columns:
                    cts = adata.obs['CellType'].dropna().unique()
                    for ct in cts:
                        if q in str(ct).lower():
                            matches.append(('celltype', str(ct)))
                            break
                adata.file.close()
            except Exception:
                pass

        # 6. Match gene names (var_names)
        if real_path and mtime:
            genes = _get_genes(real_path, mtime)
            # Exact match first, then partial
            matched_genes = [g for g in genes if q == g.lower()]
            if not matched_genes:
                matched_genes = [g for g in genes if q in g.lower()]
            for g in matched_genes[:3]:  # limit to 3 gene matches per dataset
                matches.append(('gene', g))

        if matches:
            key = (ds['tissue'], ds['disease'], ds['pmid'])
            if key not in seen:
                seen.add(key)
                results.append({
                    **ds,
                    'search_matches': matches,
                })

    return results
