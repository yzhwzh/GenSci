export interface DatasetInfo {
  species?: string
  tissue: string
  disease: string
  pmid: string
  real_path: string
  filename?: string
  size_mb?: number
  status?: string
  patient_count?: number
  sample_count?: number
  celltype_count?: number
  group_dist?: string
  tissue_obs?: string
  [key: string]: unknown
}

export interface TissueStat {
  total_datasets: number
  diseases: { name: string; count: number }[]
}

export interface StatsResponse {
  species: string[]
  tissues: string[]
  rows: Record<string, Record<string, TissueStat>>
}

export interface AbstractInfo {
  title: string
  abstract: string
  journal: string
  authors: string
  year: string
  doi: string
  methods?: string
  results?: string
}

export interface AnalysisStats {
  cells: number
  genes: number
  patient_count: number
  sample_count: number
  celltype_count: number
  cell_type_names: string[]
}

export interface AnalysisInfo {
  pmid: string
  abstract: AbstractInfo
  stats: AnalysisStats
}

export interface UmapLegendItem {
  name: string
  color?: string
  count?: number
  min?: number
  max?: number
}

export interface UmapData {
  points: [number, number][]
  colors: string[]
  legend: UmapLegendItem[]
  color_type: 'categorical' | 'continuous'
  n_cells: number
  sampled: boolean
  sample_step: number
}

export interface ExpressionRow {
  gene: string
  sample?: string
  cell_type?: string
  condition?: string
  mean_expression: number
  expression_pct: number
  n_cells: number
  n_expressing: number
}

export interface ExpressionStats {
  genes: string[]
  conditions: string[]
  samples: string[]
  cell_types: string[]
  by_sample: ExpressionRow[]
  by_celltype: ExpressionRow[]
  by_sample_celltype: ExpressionRow[]
}

export interface PerSampleRow {
  SampleID: string
  CellType: string
  CellTypeNumber: number
  CellTotalNumber: number
  CellTypeRatio: number
  Gene: string
  GeneMeanExpression: number
  GeneExpressionPct: number
  GeneExpressionNumber: number
  Group: string
}

export interface PerSampleTable {
  rows: PerSampleRow[]
  n_rows: number
}

export interface MutestResult {
  groups: string[]
  cell_types: string[]
  pairs: string[]
  mean_matrix: (number | null)[][]
  pct_matrix: (number | null)[][]
}

export interface AggregateRow {
  Gene: string
  CellType: string
  Group: string
  CellTypeNumber: number
  CellTotalNumber: number
  CellTypeRatio: number
  GeneMeanExpression: number
  GeneExpressionPct: number
  GeneExpressionNumber: number
}

export interface FisherResult {
  pairs: string[]
  cell_types: string[]
  matrix: (number | null)[][]
}

export interface AggregateTable {
  rows: AggregateRow[]
  n_rows: number
  groups: string[]
  fisher: FisherResult
}

export interface PlotResult {
  image: string
  width?: number
  height?: number
}

export interface CellRatioPlot {
  stacked_bar: string
  boxplot: string
  n_cell_types?: number
  n_samples?: number
}

export interface UmapRatioPlots {
  stacked_bar: string
  cell_count_bar: string
  ratio_boxplot: string
  pairwise?: MutestResult
  n_cell_types?: number
  n_samples?: number
  low_cell_pct?: number
}

export interface SearchMatch {
  tissue: string
  disease: string
  pmid: string
  search_matches: [string, string][]
  species?: string
  patient_count?: number
  sample_count?: number
  celltype_count?: number
  group_dist?: string
  tissue_obs?: string
  status?: string
}

export interface SearchResponse {
  query: string
  results: SearchMatch[]
}

export interface LogEntry {
  time: string
  type: string
  message: string
  detail: string
}

export interface CellxgeneInstance {
  port: number
  status: string
  title: string
  h5ad: string
  error?: string
  pid?: number
  started_at?: number
  url?: string
}

export interface LaunchResult {
  port: number
  pid: number
  status: string
  url: string
}

export const PALETTE_OPTIONS = [
  { value: 'default', label: 'Default' },
  { value: 'pastel', label: 'Pastel' },
  { value: 'bold', label: 'Bold' },
  { value: 'nature', label: 'Nature' },
  { value: 'tab10', label: 'Tab10' },
] as const

export type PaletteName = (typeof PALETTE_OPTIONS)[number]['value']
