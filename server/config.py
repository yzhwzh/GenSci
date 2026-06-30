#!/usr/bin/env python3
"""GenSci v2 configuration constants."""

import os
import sys
from pathlib import Path

# ─── Project paths ────────────────────────────────────────────
PROJECT_ROOT = Path(__file__).resolve().parent.parent  # 06.GenSci/
DATA_DIRS = [PROJECT_ROOT / 'Data']
# Add Mouse/, Monkey/ if they exist
for d in ['Mouse', 'Monkey']:
    p = PROJECT_ROOT / 'Data' / d
    if p.is_dir():
        DATA_DIRS.append(p)

# ─── Server ───────────────────────────────────────────────────
HOST = '127.0.0.1'  # bind to localhost; use reverse proxy for external
API_PORT = int(sys.argv[2] if len(sys.argv) > 2 and sys.argv[1] == '--port' else 6000)

# ─── CORS allowed origins ────────────────────────────────────
ALLOWED_ORIGINS = [
    'http://127.0.0.1:5173', 'http://127.0.0.1:5174',
    'http://localhost:5173',  'http://localhost:5174',
    'http://10.243.163.51:5173', 'http://10.243.163.51:5174',
]

# ─── Scanning ─────────────────────────────────────────────────
SCAN_INTERVAL = 30  # seconds

# ─── Cache limits ─────────────────────────────────────────────
CACHE_MAX_SIZE = 1000
PLOT_CACHE_MAX_SIZE = 500

# ─── Proxy ────────────────────────────────────────────────────
HTTP_PROXY = os.environ.get('HTTP_PROXY', 'http://10.230.68.120:3128')
os.environ.setdefault('http_proxy', HTTP_PROXY)
os.environ.setdefault('https_proxy', HTTP_PROXY)

# ─── Obs columns convention ──────────────────────────────────
OBS_COLUMNS = ['Patient', 'Sample', 'Group', 'CellType', 'Tissue']

# ─── Event log ────────────────────────────────────────────────
EVENT_LOG_MAX = 100
LOG_FILE = PROJECT_ROOT / 'GenSci.log'
MILESTONE_FILE = PROJECT_ROOT / 'milestones.json'
