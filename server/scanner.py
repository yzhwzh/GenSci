#!/usr/bin/env python3
"""Filesystem scanner for .h5ad datasets."""

import os
import sys
import time
import threading
from pathlib import Path

import anndata

from config import DATA_DIRS, SCAN_INTERVAL, OBS_COLUMNS, PROJECT_ROOT
from caches import LRUCache
from events import log_event


# ─── Global state ────────────────────────────────────────────
datasets: list[dict] = []
datasets_lock = threading.Lock()

# Cache for obs statistics: key = (str(real_path), mtime), value = dict of stats
_obs_cache = LRUCache(max_size=1000)

# Cache for gene names: key = (str(real_path), mtime), value = set of gene names
_gene_cache = LRUCache(max_size=500)


def _read_obs_stats(real_path: Path, mtime: float) -> dict:
    """Read and cache obs column statistics from an .h5ad file."""
    key = (str(real_path), mtime)
    cached = _obs_cache.get(key)
    if cached is not None:
        return cached

    try:
        adata = anndata.read_h5ad(str(real_path), backed='r')
        stats = {}
        for col in OBS_COLUMNS:
            if col not in adata.obs.columns:
                stats[f'{col.lower()}_count'] = 0
                stats[f'{col.lower()}_dist'] = ''
                continue
            vals = adata.obs[col].dropna()
            unique = vals.unique()
            stats[f'{col.lower()}_count'] = len(unique)
            # For Group & Tissue, provide the distribution/value
            if col == 'Group':
                counts = vals.value_counts()
                if 'Sample' in adata.obs.columns:
                    grp_samples = adata.obs.groupby('Group', observed=True)['Sample'].nunique()
                    stats['group_dist'] = ', '.join(
                        f'{g} {int(grp_samples.get(g, 0))} / {int(counts.get(g, 0))}'
                        for g in counts.index
                    )
                else:
                    stats['group_dist'] = ', '.join(f'{g} {int(c)}c' for g, c in counts.items())
            elif col == 'Tissue':
                stats['tissue_obs'] = unique[0] if len(unique) == 1 else ', '.join(str(u) for u in unique)
            else:
                stats[f'{col.lower()}_dist'] = ''
        adata.file.close()
        _obs_cache.set(key, stats)
        return stats
    except Exception as e:
        print(f'[GenSci] Error reading obs stats from {real_path}: {e}', file=sys.stderr)
        return {f'{c.lower()}_count': 0 for c in OBS_COLUMNS} | {'group_dist': '', 'tissue_obs': ''}


def resolve_h5ad(path: Path) -> dict | None:
    """Validate an h5ad path and return metadata, or None if invalid."""
    if not path.exists():
        return None

    # Follow symlinks
    real = path.resolve()
    if not real.is_file():
        return None

    stat = real.stat()
    size_mb = stat.st_size / (1024 * 1024)
    age_s = time.time() - stat.st_mtime

    # Check if file is empty
    if stat.st_size == 0:
        return None

    # Check if file is currently being written (modified within last 60s and growing)
    # A simple heuristic: if modified very recently, it might still be uploading
    status = 'ready'
    if age_s < 60:
        pass

    # Extract info from path structure: Data/<Species>/<Tissue>/<Disease>/<pmid>.<disease>.h5ad
    # Make path relative to DATA_DIR so parts start with species name
    from config import DATA_DIRS
    rel = None
    for dd in DATA_DIRS:
        try:
            rel = path.relative_to(dd)
            break
        except ValueError:
            continue
    if rel is None:
        rel = path.relative_to(PROJECT_ROOT)
    parts = rel.parts  # e.g. ('Human', 'Lung', 'COPD', '39121212.COPD.h5ad')

    species_keywords = {'human', 'mouse', 'monkey', 'rat'}
    species = 'Human'
    idx = 0
    if parts and parts[0].lower() in species_keywords:
        species = parts[0]
        idx = 1

    tissue = parts[idx] if len(parts) > idx else 'unknown'
    disease = parts[idx + 1] if len(parts) > idx + 1 else 'unknown'

    fname = path.stem  # e.g. '39121212.COPD' or '39121212_IPF'
    pmid = fname.split('.')[0].split('_')[0] if '_' in fname else fname.split('.')[0]

    # Read obs stats from the .h5ad file (cached by mtime for performance)
    obs_stats = _read_obs_stats(real, stat.st_mtime)

    return {
        'species': species,
        'tissue': tissue,
        'disease': disease,
        'pmid': pmid,
        'filename': path.name,
        'path': str(path),
        'real_path': str(path),  # symlink path inside Data/ (not resolved target)
        'size_mb': round(size_mb, 1),
        'status': status,
        **obs_stats,
    }


def scan_datasets():
    """Scan DATA_DIRS for .h5ad files and build dataset list."""
    global datasets
    found = []
    for data_dir in DATA_DIRS:
        if not data_dir.is_dir():
            continue
        for f in data_dir.rglob('*.h5ad'):
            info = resolve_h5ad(f)
            if info:
                found.append(info)
    with datasets_lock:
        # Detect changes for logging
        old_keys = {(d['tissue'], d['disease'], d['pmid']) for d in datasets}
        new_keys = {(d['tissue'], d['disease'], d['pmid']) for d in found}
        added = new_keys - old_keys
        removed = old_keys - new_keys
        for tissue, disease, pmid in added:
            log_event('dataset_added', f'New dataset: {tissue}/{disease} (PMID:{pmid})',
                      f'{tissue}/{disease} | PMID:{pmid} | {disease}',
                      ui_message=f'New dataset: {disease}')
        for tissue, disease, pmid in removed:
            log_event('dataset_removed', f'Removed dataset: {tissue}/{disease} (PMID:{pmid})',
                      f'{tissue}/{disease} | PMID:{pmid}',
                      ui_message=f'Removed: {disease}')
        datasets.clear()
        datasets.extend(found)


def scanner_loop():
    """Background thread that periodically rescans the filesystem."""
    while True:
        try:
            scan_datasets()
        except Exception as e:
            print(f'[GenSci Scanner] Error: {e}', file=sys.stderr)
            import traceback
            traceback.print_exc()
        time.sleep(SCAN_INTERVAL)
