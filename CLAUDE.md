# CLAUDE.md — GenSci v2

## Commands

```bash
# Dev server (Vite + Python API)
npm run dev                    # Vite frontend on :5173
python3 server/main.py         # Python API on :6000 (proxied by Vite)

# Start both together
npm run start                  # backend + frontend

# Build & type-check
npm run build                  # tsc -b && vite build
npx tsc --noEmit               # Type-check only

# Lint
npm run lint
```

## Architecture (v2 — Modular Refactor)

**GenSci v2** — single-cell data analysis platform. Refactored from a monolithic codebase into domain modules.

### Stack

| Layer | Tech |
|-------|------|
| Frontend | React 19, TypeScript 6, Tailwind CSS v4, Vite 8 |
| Routing | react-router-dom v7 |
| Interactive Viz | ECharts 6 |
| Backend | Python 3 stdlib (`ThreadingHTTPServer`) — concurrent requests |
| Static Charts | matplotlib 3.10 + seaborn 0.13 + colorcet 3.2 (base64 PNG) |
| Data | `.h5ad` (AnnData) via `anndata` (backed='r') |

### Directory Structure

```
GenSci/
├── server/
│   ├── main.py          # Entry: ThreadingHTTPServer on :6000
│   ├── config.py        # All constants (paths, ports, proxy, cache limits)
│   ├── handler.py       # HTTP handler (CORS, JSON routing)
│   ├── routes.py        # Route table — dict-based dispatch
│   ├── caches.py        # Thread-safe LRUCache class
│   ├── scanner.py       # Background .h5ad filesystem scanner (30s interval)
│   ├── search.py        # Gene/disease/PMID/celltype search
│   ├── pubmed.py        # EuropePMC abstract fetching
│   ├── events.py        # Event log + milestones
│   └── analysis/
│       ├── utils.py     # Shared: gene index resolution, group column detection, palettes
│       ├── umap.py      # UMAP coordinate extraction
│       ├── expression.py# Gene expression statistics
│       ├── stats.py     # Mann-Whitney U / Fisher exact tests
│       └── plots.py     # matplotlib/seaborn chart generation
├── src/
│   ├── main.tsx         # Entry: BrowserRouter + StrictMode
│   ├── App.tsx          # 5 routes, wrapped in ErrorBoundary
│   ├── index.css        # Tailwind v4 brand theme
│   ├── api/             # Shared API client layer
│   │   ├── client.ts    # apiFetch + cachedFetch with TTL
│   │   ├── types.ts     # All API response types (single source of truth)
│   │   ├── datasets.ts  # Dataset/tissue/stats endpoints
│   │   ├── analysis.ts  # UMAP, expression, plot, table endpoints
│   │   └── search.ts    # Search + log endpoints
│   ├── pages/
│   │   ├── HomePage.tsx       # Two-column layout
│   │   ├── TissuePage.tsx     # Dataset table per tissue
│   │   ├── DatasetPage.tsx    # Dataset detail (placeholder)
│   │   ├── AnalysisPage.tsx   # Analysis hub (imports sub-components)
│   │   └── SearchPage.tsx     # Search results
│   ├── components/
│   │   ├── ErrorBoundary.tsx  # React error boundary
│   │   ├── Header.tsx         # Logo + search (debounced dropdown)
│   │   ├── CoreDatasets.tsx   # 28 organ cards with icons
│   │   ├── TissueAtlas.tsx    # SVG body map with GEPIA paths
│   │   ├── StatsTable.tsx     # Tissue×species cross-tabulation
│   │   ├── UpdateLog.tsx      # Milestone + event feed
│   │   └── analysis/          # AnalysisPage sub-components
│   │       ├── InfoPanel.tsx, UmapPlot.tsx, ZoomableImage.tsx
│   │       ├── PlotImage.tsx, DetailTable.tsx, MuTestTable.tsx
│   │       ├── BoxPlotContainer.tsx, AggregateDetailTable.tsx
│   │       ├── FisherTable.tsx, ExpressionChartContainer.tsx
│   │       ├── DragHandle.tsx, UmapTabContent.tsx
│   └── data/
│       └── mockData.ts    # Organ paths, datasets, icons data
```

### Data Layout

```
06.GenSci/                 # PROJECT_ROOT (server/config.py)
├── Data/                  # All dataset symlinks organized by species
│   ├── Human/
│   │   ├── Lung/COPD/*.h5ad       # Symlinks to /data/yuanwuzhou/08.GEO/...
│   │   ├── Lung/IPF/*.h5ad
│   │   ├── Lung/ILD/*.h5ad
│   │   └── Ulterus/EM/*.h5ad
│   ├── Mouse/             # (future)
│   └── Monkey/            # (future)
├── GenSci.log             # JSONL event log
└── milestones.json        # Development milestones
```

### API Endpoints

| Method | Endpoint | File | Description |
|--------|----------|------|-------------|
| GET | `/api/datasets` | routes.py | List datasets, optional `?tissue=` |
| GET | `/api/search` | routes.py | Search across genes/diseases/PMIDs |
| GET | `/api/tissues` | routes.py | Distinct tissue list |
| GET | `/api/stats` | routes.py | Tissue×species cross-tabulation |
| GET | `/api/log` | routes.py | Event log + milestones |
| GET | `/api/analysis-info` | routes.py | Dataset abstract + stats |
| GET | `/api/umap-data` | routes.py | UMAP coordinates |
| GET | `/api/search-genes` | routes.py | Gene name autocomplete |
| GET | `/api/expression-stats` | routes.py | Gene expression statistics |
| GET | `/api/per-sample-table` | routes.py | Per-sample detail table |
| GET | `/api/per-sample-mutest` | routes.py | Mann-Whitney U test |
| GET | `/api/aggregate-table` | routes.py | Per-group aggregate table |
| GET | `/api/plot` | routes.py | matplotlib boxplot/barplot |
| GET | `/api/cell-ratio-plot` | routes.py | Cell ratio plots |
| GET | `/api/umap-ratio-plots` | routes.py | UMAP ratio plots |
| POST | `/api/milestone` | routes.py | Add development milestone |

### Key Design Decisions

1. **ThreadingHTTPServer** — Each request gets its own thread; slow .h5ad reads don't block other users. No external framework needed.
2. **LRU caches** — All caches bounded by max size (default 1000 entries). Prevents memory leak.
3. **Path traversal protection** — All `real_path` parameters validated against whitelist of data directories.
4. **No silent error swallowing** — Every `except` block logs the error.
5. **Modular backend** — Each domain in its own file. Adding a feature = adding one file + one route entry.
6. **Shared frontend API layer** — `src/api/client.ts` + `src/api/types.ts` is the single source of truth. No more duplicate fetch() calls.
7. **Bounded scanner interval** — 30s (was 5s) — adequate for symlink-based data directories.
