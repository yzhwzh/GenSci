import { useEffect, useState } from 'react'
import { fetchStats } from '../api/datasets'
import type { StatsResponse } from '../api/types'

const ALL_SPECIES = ['Human', 'Mouse', 'Monkey']

export default function StatsTable() {
  const [stats, setStats] = useState<StatsResponse | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchStats()
      .then(setStats)
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [])

  if (loading) return null
  if (!stats || stats.tissues.length === 0) return null

  return (
    <section>
      <h2 className="text-base font-semibold text-brand-dark mb-3">
        Dataset Statistics by Tissue
      </h2>
      <div className="bg-white rounded-xl border border-brand-border shadow-sm overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="bg-gray-50 border-b border-gray-200">
              <th className="text-left py-3 px-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">Tissue</th>
              {ALL_SPECIES.map((sp) => (
                <th key={sp} className="text-left py-3 px-4 text-xs font-semibold text-gray-500 uppercase tracking-wider">
                  {sp}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-100">
            {stats.tissues.map((tis) => (
              <tr key={tis} className="hover:bg-blue-50/40 transition-colors">
                <td className="py-3 px-4 text-sm font-medium text-gray-800 capitalize whitespace-nowrap">
                  {tis}
                </td>
                {ALL_SPECIES.map((sp) => {
                  const cell = stats.rows[tis]?.[sp]
                  const diseases = cell?.diseases ?? []
                  return (
                    <td key={sp} className="py-3 px-4">
                      {!cell || diseases.length === 0 ? (
                        <span className="text-xs text-gray-300">-</span>
                      ) : (
                        <div className="flex flex-wrap gap-x-3 gap-y-1">
                          {diseases.map((d) => (
                            <span key={d.name} className="text-xs text-gray-600 whitespace-nowrap">
                              {d.name} <span className="font-medium text-gray-800">{d.count}</span>
                            </span>
                          ))}
                          <span className="text-[11px] text-gray-400 border-l border-gray-200 pl-3">
                            {cell.total_datasets} dataset{cell.total_datasets > 1 ? 's' : ''}
                          </span>
                        </div>
                      )}
                    </td>
                  )
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}
