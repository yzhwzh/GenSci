import { apiFetch, cachedFetch } from './client'
import type {
  AnalysisInfo,
  UmapData,
  ExpressionStats,
  PerSampleTable,
  MutestResult,
  AggregateTable,
  PlotResult,
  CellRatioPlot,
  UmapRatioPlots,
} from './types'

export async function fetchAnalysisInfo(pmid: string, realPath: string): Promise<AnalysisInfo> {
  return apiFetch<AnalysisInfo>(`/api/analysis-info?pmid=${pmid}&real_path=${encodeURIComponent(realPath)}`)
}

export async function fetchUmapData(
  realPath: string,
  colorBy: string,
  maxPoints = 50000,
  gene?: string,
  palette = 'default'
): Promise<UmapData> {
  let url = `/api/umap-data?real_path=${encodeURIComponent(realPath)}&color_by=${colorBy}&max_points=${maxPoints}&palette=${palette}`
  if (colorBy === 'Gene' && gene?.trim()) {
    url += `&gene=${encodeURIComponent(gene.trim())}`
  }
  return cachedFetch<UmapData>(url)
}

export async function searchGenes(realPath: string, query: string): Promise<string[]> {
  const data = await apiFetch<{ genes: string[] }>(
    `/api/search-genes?real_path=${encodeURIComponent(realPath)}&q=${encodeURIComponent(query)}`
  )
  return Array.isArray(data.genes) ? data.genes : []
}

export async function fetchExpressionStats(
  realPath: string,
  genes: string,
  groupBy = 'sample',
  cellType?: string,
  conditionCol?: string
): Promise<ExpressionStats> {
  const params = new URLSearchParams({ real_path: realPath, genes, group_by: groupBy })
  if (cellType) params.set('cell_type', cellType)
  if (conditionCol) params.set('condition_col', conditionCol)
  return apiFetch<ExpressionStats>(`/api/expression-stats?${params}`)
}

export async function fetchPerSampleTable(
  realPath: string,
  genes: string,
  groupCol = 'Group',
  celltypeCol = 'CellType'
): Promise<PerSampleTable> {
  const params = new URLSearchParams({
    real_path: realPath,
    genes,
    group_col: groupCol,
    celltype_col: celltypeCol,
  })
  return apiFetch<PerSampleTable>(`/api/per-sample-table?${params}`)
}

export async function fetchPerSampleMutest(
  realPath: string,
  genes: string,
  groupCol = 'Group',
  celltypeCol = 'CellType',
  minCells = 10
): Promise<MutestResult> {
  const params = new URLSearchParams({
    real_path: realPath,
    genes,
    group_col: groupCol,
    celltype_col: celltypeCol,
    min_cells: String(minCells),
  })
  return apiFetch<MutestResult>(`/api/per-sample-mutest?${params}`)
}

export async function fetchAggregateTable(
  realPath: string,
  genes: string,
  groupCol = 'Group',
  celltypeCol = 'CellType'
): Promise<AggregateTable> {
  const params = new URLSearchParams({
    real_path: realPath,
    genes,
    group_col: groupCol,
    celltype_col: celltypeCol,
  })
  return apiFetch<AggregateTable>(`/api/aggregate-table?${params}`)
}

export async function fetchPlot(
  realPath: string,
  gene: string,
  conditionCol: string,
  metric: string,
  plotType: 'boxplot' | 'barplot',
  minCells?: number,
  palette = 'default'
): Promise<PlotResult> {
  const params = new URLSearchParams({
    real_path: realPath,
    gene,
    condition_col: conditionCol,
    metric,
    plot_type: plotType,
    palette,
  })
  if (minCells !== undefined) params.set('min_cells', String(minCells))
  return apiFetch<PlotResult>(`/api/plot?${params}`)
}

export async function fetchCellRatioPlot(
  realPath: string,
  conditionCol: string,
  palette = 'default'
): Promise<CellRatioPlot> {
  const params = new URLSearchParams({ real_path: realPath, condition_col: conditionCol, palette })
  return apiFetch<CellRatioPlot>(`/api/umap-ratio-plots?${params}`)
}

export async function fetchUmapRatioPlots(
  realPath: string,
  groupVar = 'Group',
  palette = 'default'
): Promise<UmapRatioPlots> {
  const params = new URLSearchParams({ real_path: realPath, group_var: groupVar, palette })
  return cachedFetch<UmapRatioPlots>(`/api/umap-ratio-plots?${params}`)
}

