import ZoomableImage from './ZoomableImage'
import type { ToolResult } from '../../api/types'

export default function SkillResultCard({ result, showDownload }: { result: ToolResult; showDownload?: boolean }) {
  const data = result.result as Record<string, unknown> | undefined
  const error = result.error

  if (error) {
    return (
      <div className="bg-red-50 border border-red-200 rounded-lg p-3">
        <div className="text-[10px] font-semibold text-red-500 uppercase mb-1">{result.name} — Error</div>
        <p className="text-xs text-red-600">{error}</p>
      </div>
    )
  }

  if (!data) return null

  return (
    <div className="bg-white border border-gray-200 rounded-lg overflow-hidden">
      <div className="flex items-center justify-between px-3 py-1.5 bg-gray-50 border-b border-gray-100">
        <span className="text-[10px] font-semibold text-gray-400 uppercase tracking-wider">{result.name}</span>
        {showDownload && (
          <DownloadButton data={data} name={result.name} />
        )}
      </div>
      <div className="p-3 space-y-2 max-h-96 overflow-y-auto">
        <DataView data={data} name={result.name} showDownload={showDownload} />
        {data._generated_code && (
          <details className="text-[10px]">
            <summary className="cursor-pointer text-blue-500 hover:text-blue-700 font-medium">View generated code</summary>
            <pre className="mt-1 bg-gray-50 border border-gray-200 rounded p-2 text-[9px] text-gray-600 overflow-x-auto whitespace-pre-wrap max-h-40 overflow-y-auto">{data._generated_code as string}</pre>
          </details>
        )}
      </div>
    </div>
  )
}

function DownloadButton({ data, name }: { data: Record<string, unknown>; name: string }) {
  const plotKey = Object.keys(data).find(k => typeof data[k] === 'string' && (data[k] as string).startsWith('iVBOR'))
  if (!plotKey) return null
  const base64 = data[plotKey] as string
  return (
    <a
      href={`data:image/png;base64,${base64}`}
      download={`${name}.png`}
      className="text-[9px] text-blue-500 hover:text-blue-700 hover:underline flex items-center gap-1"
      onClick={e => e.stopPropagation()}
    >
      ⬇ Download
    </a>
  )
}

function DataView({ data, name, showDownload }: { data: Record<string, unknown>; name: string; showDownload?: boolean }) {
  // Support both inline base64 and server-stored plot via plot_id
  const plotKey = Object.keys(data).find(k => typeof data[k] === 'string' && (data[k] as string).startsWith('iVBOR'))
  const plotId = data.plot_id as string | undefined
  if (plotKey) {
    const base64 = data[plotKey] as string
    return (
      <div className="flex flex-col items-center">
        <ZoomableImage src={`data:image/png;base64,${base64}`} alt={name} className="max-w-full max-h-64 object-contain" />
        {showDownload && (
          <a href={`data:image/png;base64,${base64}`} download={`${name}.png`}
            className="text-[9px] text-blue-500 hover:text-blue-700 mt-1 flex items-center gap-1">
            ⬇ Download PNG
          </a>
        )}
      </div>
    )
  }
  if (plotId) {
    return (
      <div className="flex flex-col items-center">
        <ZoomableImage src={`/api/skill-plot?id=${plotId}`} alt={name} className="max-w-full max-h-64 object-contain" />
        {showDownload && (
          <a href={`/api/skill-plot?id=${plotId}`} download={`${name}.png`}
            className="text-[9px] text-blue-500 hover:text-blue-700 mt-1 flex items-center gap-1">
            ⬇ Download PNG
          </a>
        )}
      </div>
    )
  }

  if (data.markers && typeof data.markers === 'object') {
    return <MarkersTable data={data.markers as Record<string, unknown>} />
  }

  if (Array.isArray(data.degs)) {
    return <DEGTable degs={data.degs as Array<Record<string, unknown>>} />
  }

  if (Array.isArray(data.related_genes)) {
    return <RelatedGenesTable genes={data.related_genes as Array<Record<string, unknown>>} />
  }

  if (Array.isArray(data.matches)) {
    return <ListDisplay items={data.matches as string[]} title="Matching Genes" />
  }

  // Shell results: show command in code box instead of raw key-value pairs
  if (data._command) {
    return <ShellCodeBlock data={data} />
  }

  if (Array.isArray(data.cell_types) || Array.isArray(data.groups)) {
    return <SummaryView data={data} />
  }

  return (
    <div className="grid grid-cols-2 gap-x-3 gap-y-1">
      {Object.entries(data).map(([key, val]) => (
        <div key={key} className="col-span-2 flex items-start gap-2">
          <span className="text-[10px] font-medium text-gray-400 w-28 shrink-0">{key}</span>
          <span className="text-[11px] text-gray-700 break-all">
            {Array.isArray(val) ? `[${val.length} items]` : String(val).slice(0, 200)}
          </span>
        </div>
      ))}
    </div>
  )
}

function MarkersTable({ data }: { data: Record<string, unknown> }) {
  const names = data.names as Record<string, string> | undefined
  const scores = data.scores as Record<string, number> | undefined
  const rawGroup = data.group as Record<string, string> | string[] | undefined

  if (!names || !rawGroup) return <pre className="text-[10px] text-gray-600">{JSON.stringify(data, null, 2)}</pre>

  // OV format: names={'0':'SCARA5', '1':'SFRP2'}, group={'0':'ATI','1':'ATI'}
  const groupArr: string[] = Array.isArray(rawGroup) ? rawGroup : Object.values(rawGroup)
  const uniqueGroups = [...new Set(groupArr)]

  // Build {cellType: [{gene, score}]}
  const byGroup: Record<string, { gene: string; score: number | null }[]> = {}
  const keys = Object.keys(names)
  for (let i = 0; i < keys.length; i++) {
    const ct = groupArr[i] || 'Unknown'
    if (!byGroup[ct]) byGroup[ct] = []
    byGroup[ct].push({
      gene: names[keys[i]] || '',
      score: scores ? (scores[keys[i]] ?? null) : null,
    })
  }

  return (
    <table className="w-full text-[10px]">
      <thead>
        <tr className="text-gray-400 border-b border-gray-100">
          <th className="text-left font-medium px-1 py-0.5">Group</th>
          <th className="text-left font-medium px-1 py-0.5">Top Genes</th>
          <th className="text-right font-medium px-1 py-0.5">Score</th>
        </tr>
      </thead>
      <tbody>
        {uniqueGroups.slice(0, 10).map((g) => {
          const items = byGroup[g] || []
          return (
            <tr key={g} className="border-b border-gray-50 hover:bg-gray-50">
              <td className="px-1 py-0.5 font-medium text-gray-700">{g}</td>
              <td className="px-1 py-0.5 text-gray-600">{items.slice(0, 5).map(i => i.gene).join(', ')}</td>
              <td className="px-1 py-0.5 text-right text-gray-500 font-mono">{items[0]?.score?.toFixed(3) ?? '-'}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function DEGTable({ degs }: { degs: Array<Record<string, unknown>> }) {
  return (
    <table className="w-full text-[10px]">
      <thead>
        <tr className="text-gray-400 border-b border-gray-100">
          <th className="text-left font-medium px-1 py-0.5">Gene</th>
          <th className="text-right font-medium px-1 py-0.5">log2FC</th>
          <th className="text-right font-medium px-1 py-0.5">p-value</th>
          <th className="text-right font-medium px-1 py-0.5">padj</th>
        </tr>
      </thead>
      <tbody>
        {degs.slice(0, 20).map((d) => {
          const padj = d.padj as number
          const sig = padj !== undefined && padj <= 0.05
          return (
            <tr key={d.gene as string} className={`border-b border-gray-50 hover:bg-gray-50 ${sig ? 'bg-red-50/50' : ''}`}>
              <td className="px-1 py-0.5 font-medium text-gray-700">{d.gene as string}</td>
              <td className="px-1 py-0.5 text-right font-mono text-gray-600">{(d.log2fc as number)?.toFixed(3)}</td>
              <td className="px-1 py-0.5 text-right font-mono text-gray-500">{(d.pvalue as number) < 0.001 ? '<0.001' : (d.pvalue as number)?.toFixed(4)}</td>
              <td className={`px-1 py-0.5 text-right font-mono ${sig ? 'text-red-600 font-bold' : 'text-gray-500'}`}>
                {padj < 0.001 ? '<0.001' : padj?.toFixed(4)}
              </td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function RelatedGenesTable({ genes }: { genes: Array<Record<string, unknown>> }) {
  return (
    <table className="w-full text-[10px]">
      <thead>
        <tr className="text-gray-400 border-b border-gray-100">
          <th className="text-left font-medium px-1 py-0.5">Gene</th>
          <th className="text-right font-medium px-1 py-0.5">Correlation</th>
          <th className="text-right font-medium px-1 py-0.5">p-value</th>
        </tr>
      </thead>
      <tbody>
        {genes.slice(0, 20).map((g) => {
          const corr = g.correlation as number
          const pval = (g.pvalue as number) ?? 1
          const strong = Math.abs(corr) > 0.3
          return (
            <tr key={g.gene as string} className={`border-b border-gray-50 hover:bg-gray-50 ${strong ? 'bg-blue-50/50' : ''}`}>
              <td className="px-1 py-0.5 font-medium text-gray-700">{g.gene as string}</td>
              <td className={`px-1 py-0.5 text-right font-mono ${strong ? 'text-blue-600 font-semibold' : 'text-gray-500'}`}>
                {corr?.toFixed(4) ?? '-'}
              </td>
              <td className="px-1 py-0.5 text-right font-mono text-gray-500">{pval < 0.001 ? '<0.001' : pval.toFixed(4)}</td>
            </tr>
          )
        })}
      </tbody>
    </table>
  )
}

function ListDisplay({ items, title }: { items: string[]; title: string }) {
  return (
    <div>
      <div className="text-[10px] text-gray-400 mb-1">{title} ({items.length})</div>
      <div className="flex flex-wrap gap-1">
        {items.map(item => (
          <span key={item} className="text-[10px] bg-gray-100 text-gray-600 px-1.5 py-0.5 rounded">{item}</span>
        ))}
      </div>
    </div>
  )
}

function SummaryView({ data }: { data: Record<string, unknown> }) {
  return (
    <div className="space-y-2">
      <div className="flex flex-wrap gap-2">
        {data.n_cells !== undefined && <StatBadge label="Cells" value={String(data.n_cells)} />}
        {data.n_genes !== undefined && <StatBadge label="Genes" value={String(data.n_genes)} />}
        {data.n_samples !== undefined && <StatBadge label="Samples" value={String(data.n_samples)} />}
        {data.n_patients !== undefined && <StatBadge label="Patients" value={String(data.n_patients)} />}
      </div>

      {Array.isArray(data.cell_types) && (
        <div>
          <div className="text-[10px] font-medium text-gray-400 mb-1">Cell Types</div>
          <div className="flex flex-wrap gap-1">
            {(data.cell_types as Array<{ name: string; count: number }>).slice(0, 15).map(ct => (
              <span key={ct.name} className="text-[10px] bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded">
                {ct.name}: {ct.count.toLocaleString()}
              </span>
            ))}
          </div>
        </div>
      )}

      {Array.isArray(data.groups) && (
        <div>
          <div className="text-[10px] font-medium text-gray-400 mb-1">Groups</div>
          <div className="flex flex-wrap gap-1">
            {(data.groups as Array<{ name: string; count: number }>).map(g => (
              <span key={g.name} className="text-[10px] bg-green-50 text-green-600 px-1.5 py-0.5 rounded">
                {g.name}: {g.count.toLocaleString()}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

function ShellCodeBlock({ data }: { data: Record<string, unknown> }) {
  const command = data._command as string
  const stdout = data.stdout as string
  // Extract script name from command for display
  const scriptMatch = command.match(/([^/\s]+\.py)/)
  const scriptName = scriptMatch ? scriptMatch[1] : ''

  return (
    <div className="space-y-1">
      {scriptName && (
        <span className="inline-block text-[9px] bg-blue-50 text-blue-600 px-1.5 py-0.5 rounded font-mono">{scriptName}</span>
      )}
      <div className="text-[10px] text-gray-400">Executed command</div>
      <pre className="text-[9px] bg-gray-900 text-green-400 rounded p-2 overflow-x-auto whitespace-pre-wrap max-h-32 overflow-y-auto font-mono leading-relaxed">
        {command}
      </pre>
      {stdout && (
        <details className="text-[10px]">
          <summary className="cursor-pointer text-gray-400 hover:text-gray-600">View full output</summary>
          <pre className="text-[9px] bg-gray-50 border border-gray-200 rounded p-2 mt-1 text-gray-600 overflow-x-auto whitespace-pre-wrap max-h-40 overflow-y-auto">{stdout}</pre>
        </details>
      )}
    </div>
  )
}

function StatBadge({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-gray-100 rounded-lg px-2.5 py-1.5 text-center min-w-[60px]">
      <div className="text-[9px] text-gray-400 uppercase">{label}</div>
      <div className="text-xs font-semibold text-gray-700">{value}</div>
    </div>
  )
}
