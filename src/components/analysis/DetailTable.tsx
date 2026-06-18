import { useEffect, useState } from 'react'
import { Loader2 } from 'lucide-react'
import { cachedFetch } from '../../api/client'
import type { PerSampleRow } from '../../api/types'

const COLUMNS = [
  { key: 'SampleID', label: 'Sample' },
  { key: 'CellType', label: 'CellType' },
  { key: 'CellTypeNumber', label: 'Cell #' },
  { key: 'CellTotalNumber', label: 'Total Cells' },
  { key: 'CellTypeRatio', label: 'Ratio %' },
  { key: 'Gene', label: 'Gene' },
  { key: 'GeneMeanExpression', label: 'Mean Expression' },
  { key: 'GeneExpressionPct', label: 'Expressing %' },
  { key: 'GeneExpressionNumber', label: 'Expressing Cells #' },
  { key: 'Group', label: 'Group' },
]

export default function DetailTable({
  realPath,
  gene,
}: {
  realPath: string
  gene: string
}) {
  const [rows, setRows] = useState<PerSampleRow[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!realPath || !gene) return
    setLoading(true)
    const params = new URLSearchParams({ real_path: realPath, genes: gene, group_col: 'Group' })
    cachedFetch<{ rows?: PerSampleRow[]; error?: string }>(`/api/per-sample-table?${params}`)
      .then(d => {
        if (d.rows) setRows(d.rows)
        else console.error('Table error:', d.error)
      }).catch(e => console.error(e))
      .finally(() => setLoading(false))
  }, [realPath, gene])

  if (loading) {
    return <div className="flex items-center justify-center py-4 text-xs text-gray-400"><Loader2 className="w-4 h-4 animate-spin mr-1" />Loading table...</div>
  }
  if (!rows.length) {
    return <div className="text-xs text-gray-400 py-4 text-center">No data</div>
  }

  const downloadCSV = () => {
    const headers = COLUMNS.map(c => c.label)
    const csvRows = [headers.join(',')]
    for (const row of rows) {
      const vals = COLUMNS.map(c => {
        const v = row[c.key as keyof PerSampleRow]
        return typeof v === 'string' && v.includes(',') ? `"${v}"` : String(v ?? '')
      })
      csvRows.push(vals.join(','))
    }
    const blob = new Blob([csvRows.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url; a.download = `per_sample_detail.csv`; a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="overflow-auto">
      <div className="flex items-center justify-end px-2 py-0.5">
        <button onClick={downloadCSV}
          className="text-[10px] text-blue-600 hover:text-blue-800 hover:underline font-medium">Download CSV</button>
      </div>
      <table className="w-full text-[10px] border-collapse">
        <thead>
          <tr className="bg-gray-50 text-gray-500 sticky top-0 z-10">
            {COLUMNS.map(col => (
              <th key={col.key} className="px-1.5 py-1 text-left font-medium whitespace-nowrap border-r border-gray-200 last:border-r-0">{col.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr key={i} className="border-t border-gray-100 hover:bg-gray-50">
              <td className="px-1.5 py-0.5 text-gray-700 border-r border-gray-100">{row.SampleID}</td>
              <td className="px-1.5 py-0.5 text-gray-700 border-r border-gray-100">{row.CellType}</td>
              <td className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{row.CellTypeNumber}</td>
              <td className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{row.CellTotalNumber}</td>
              <td className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{row.CellTypeRatio.toFixed(2)}</td>
              <td className="px-1.5 py-0.5 text-gray-700 border-r border-gray-100 font-medium">{row.Gene}</td>
              <td className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{row.GeneMeanExpression.toFixed(4)}</td>
              <td className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{row.GeneExpressionPct.toFixed(2)}</td>
              <td className="px-1.5 py-0.5 text-right text-gray-700 border-r border-gray-100">{row.GeneExpressionNumber}</td>
              <td className="px-1.5 py-0.5 text-gray-700">{row.Group}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
