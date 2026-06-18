import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { cachedFetch } from '../../api/client'
import type { AggregateRow, FisherResult } from '../../api/types'

interface AggregateTableData {
  rows: AggregateRow[]
  groups: string[]
  fisher: FisherResult
}

const STAT_COLS = [
  { key: 'CellTypeNumber' as const, label: 'Cell #' },
  { key: 'CellTotalNumber' as const, label: 'Total Cells' },
  { key: 'CellTypeRatio' as const, label: 'Ratio %' },
  { key: 'GeneMeanExpression' as const, label: 'Mean Expr.' },
  { key: 'GeneExpressionPct' as const, label: 'Expr. %' },
  { key: 'GeneExpressionNumber' as const, label: 'Expr. #' },
]
type StatKey = (typeof STAT_COLS)[number]['key']

export default function AggregateDetailTable({
  realPath,
  gene,
}: {
  realPath: string
  gene: string
}) {
  const [data, setData] = useState<AggregateTableData | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!realPath || !gene) return
    setLoading(true)
    const params = new URLSearchParams({ real_path: realPath, genes: gene, group_col: 'Group' })
    cachedFetch<AggregateTableData>(`/api/aggregate-table?${params}`)
      .then(d => {
        if (d.rows) setData(d)
        else console.error('Aggregate table error:', (d as any).error)
      }).catch(e => console.error(e))
      .finally(() => setLoading(false))
  }, [realPath, gene])

  if (loading) return <div className="flex items-center justify-center py-4 text-xs text-gray-400"><Loader2 className="w-4 h-4 animate-spin mr-1" />Loading...</div>
  if (!data?.rows.length) return <div className="text-xs text-gray-400 py-4 text-center">No data</div>

  const { rows, groups } = data
  const cellTypes = [...new Set(rows.map(r => r.CellType))]
  const genes = [...new Set(rows.map(r => r.Gene))]

  const lookup = new Map<string, AggregateRow>()
  for (const r of rows) lookup.set(`${r.Gene}|${r.CellType}|${r.Group}`, r)

  const STAT_COLS_SHORT = STAT_COLS.map(sc => sc.label)
  const COL_HEADERS: { label: string; key: string; group?: string }[] = [
    { label: 'Gene', key: '_gene' },
    { label: 'CellType', key: '_ct' },
  ]
  for (const g of groups) {
    for (const sc of STAT_COLS) {
      COL_HEADERS.push({ label: `${sc.label}_${g}`, key: `${sc.key}|${g}`, group: g })
    }
  }

  const downloadCSV = () => {
    const csvRows = [COL_HEADERS.map(c => c.label).join(',')]
    for (const ct of cellTypes) {
      for (const gn of genes) {
        const vals = COL_HEADERS.map(ch => {
          if (ch.key === '_gene') return gn
          if (ch.key === '_ct') return ct
          const [statKey, grp] = ch.key.split('|')
          const r = lookup.get(`${gn}|${ct}|${grp}`)
          if (!r) return ''
          const v = r[statKey as StatKey]
          return v != null ? String(v) : ''
        })
        csvRows.push(vals.join(','))
      }
    }
    const blob = new Blob([csvRows.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = 'aggregate_detail.csv'; a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="overflow-auto max-h-full">
      <div className="flex items-center justify-end px-2 py-0.5">
        <button onClick={downloadCSV} className="text-[10px] text-blue-600 hover:text-blue-800 hover:underline font-medium">Download CSV</button>
      </div>
      <table className="w-full text-[10px] border-collapse">
        <thead>
          <tr className="bg-gray-100 text-gray-600 sticky top-0 z-10">
            <th colSpan={1} className="px-1.5 py-0.5 text-left font-semibold border-r border-gray-300">Gene</th>
            <th colSpan={1} className="px-1.5 py-0.5 text-left font-semibold border-r border-gray-300">CellType</th>
            {groups.map(g => (
              <th key={g} colSpan={STAT_COLS.length} className="px-1.5 py-0.5 text-center font-semibold border-r border-gray-300 bg-gray-100">{g}</th>
            ))}
          </tr>
          <tr className="bg-gray-50 text-gray-500 sticky top-[22px] z-10">
            <th className="px-1.5 py-0.5 text-left font-medium border-r border-gray-200">&nbsp;</th>
            <th className="px-1.5 py-0.5 text-left font-medium border-r border-gray-200">&nbsp;</th>
            {groups.map(g => STAT_COLS_SHORT.map((label, si) => (
              <th key={`${g}|${si}`} className="px-1 py-0.5 text-right font-medium whitespace-nowrap border-r border-gray-200 last:border-r-0">{label}</th>
            )))}
          </tr>
        </thead>
        <tbody>
          {cellTypes.map(ct =>
            genes.map(gn => {
              const cells = COL_HEADERS.map(ch => {
                if (ch.key === '_gene') return <td key="g" className="px-1.5 py-0.5 text-gray-700 border-r border-gray-100 font-medium">{gn}</td>
                if (ch.key === '_ct') return <td key="ct" className="px-1.5 py-0.5 text-gray-700 border-r border-gray-100">{ct}</td>
                const [statKey, grp] = ch.key.split('|')
                const r = lookup.get(`${gn}|${ct}|${grp}`)
                let val: string | number = ''
                if (r) {
                  const v = r[statKey as StatKey]
                  val = typeof v === 'number' && statKey === 'GeneMeanExpression' ? v.toFixed(4)
                    : typeof v === 'number' && (statKey === 'CellTypeRatio' || statKey === 'GeneExpressionPct') ? v.toFixed(2)
                    : v ?? ''
                }
                return <td key={ch.key} className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{val}</td>
              })
              return <tr key={`${gn}|${ct}`} className="border-t border-gray-100 hover:bg-gray-50">{cells}</tr>
            })
          )}
        </tbody>
      </table>
    </div>
  )
}
