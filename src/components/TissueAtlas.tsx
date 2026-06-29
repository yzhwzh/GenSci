import { useState, useEffect } from 'react'
import { useNavigate } from 'react-router-dom'
import { fetchDatasets } from '../api/datasets'
import { ORGAN_SHAPES } from '../data/mockData'
import { SPECIES_ORGANS } from '../data/organShapes'
import type { DatasetInfo } from '../api/types'

interface TissueDiseaseMap {
  [tissue: string]: { name: string; count: number }[]
}

// Body outlines embedded from EBI SVGs for coordinate alignment
const MOUSE_OUTLINE = 'M 14.23559,156.43978 C 14.091693,156.05186 14.548878,155.4643 15.58594,154.7044 16.104368,154.32453 17.437759,153.44937 18.549492,152.75648 19.661249,152.0636 20.943574,151.45046 21.399206,151.39118 21.854857,151.3319 22.21181,151.44857 22.19245,151.65049 22.173086,151.8524 21.04794,152.20997 19.694942,152.44523 18.341952,152.6805 17.029639,152.94732 16.377777,153.13966 15.7259,153.33201 14.711142,154.36998 14.425334,154.92526 13.303336,157.08067 14.23559,156.43978 Z'

function getOrganShapes(species: string) {
  if (species === 'Human') return ORGAN_SHAPES
  return SPECIES_ORGANS[species] || []
}

function getViewBox(species: string) {
  if (species === 'Mouse') return '0 0 85 160'
  if (species === 'Monkey') return '0 0 145 125'
  return '0 0 1000 1500'
}

function getBodyOutline(species: string) {
  if (species === 'Human') return ''
  if (species === 'Mouse') return MOUSE_OUTLINE
  return ''
}

export default function TissueAtlas() {
  const navigate = useNavigate()
  const [hoveredSlug, setHoveredSlug] = useState<string | null>(null)
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 })
  const [tissueDiseases, setTissueDiseases] = useState<TissueDiseaseMap>({})
  const [species, setSpecies] = useState('Human')

  useEffect(() => {
    const loadData = () => {
      fetchDatasets().then((data: DatasetInfo[]) => {
        if (!Array.isArray(data)) return
        const map: TissueDiseaseMap = {}
        for (const d of data) {
          const t = d.tissue?.toLowerCase() || ''
          if (!map[t]) map[t] = []
          const e = map[t].find(x => x.name === d.disease)
          if (e) e.count++; else map[t].push({ name: d.disease, count: 1 })
        }
        setTissueDiseases(map)
      }).catch(() => {})
    }
    loadData()
    const i = setInterval(loadData, 10000)
    return () => clearInterval(i)
  }, [])

  const organShapes = getOrganShapes(species)
  const bodyOutline = getBodyOutline(species)
  const hovered = hoveredSlug ? organShapes.find(o => o.slug === hoveredSlug) : null
  const liveDiseases = hoveredSlug ? (tissueDiseases[hoveredSlug] ?? []) : []

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-base font-semibold text-brand-dark">Browse by Tissue atlas</h2>
        <div className="flex items-center gap-1 bg-gray-100 rounded-lg p-0.5">
          {['Human', 'Mouse', 'Monkey'].map(sp => (
            <button key={sp} onClick={() => setSpecies(sp)}
              className={`text-[11px] font-medium px-2.5 py-1 rounded-md transition-colors ${
                species === sp ? 'bg-white text-brand shadow-sm' : 'text-gray-500 hover:text-gray-700'
              }`}>{sp}</button>
          ))}
        </div>
      </div>
      <div className="bg-white rounded-xl border border-brand-border shadow-sm p-4">
        <div className="relative flex justify-center" onMouseMove={e => {
          const r = e.currentTarget.getBoundingClientRect()
          setMousePos({ x: e.clientX - r.left, y: e.clientY - r.top })
        }}>
          <div className="relative w-[280px] shrink-0">
            <svg viewBox={getViewBox(species)} className="w-full h-auto block">
              {species === 'Human' ? (
                <>
                  <image href="/shape-body.png" x="0" y="0" width="100%" height="100%" opacity="0.4" preserveAspectRatio="xMinYMin meet" />
                </>
              ) : (
                <path d={bodyOutline} fill="rgba(200,200,210,0.2)" stroke="rgba(59, 68, 172, 0.15)" strokeWidth="1" />
              )}
              {organShapes.map(organ => {
                const isHovered = hoveredSlug === organ.slug
                return (
                  <g key={organ.slug} className="pointer-events-auto cursor-pointer"
                    onClick={() => navigate(`/tissue/${organ.slug}`)}
                    onMouseEnter={() => setHoveredSlug(organ.slug)}
                    onMouseLeave={() => setHoveredSlug(null)}
                    role="button" aria-label={`${organ.label}`}>
                    {organ.paths.map((d: string, i: number) => (
                      <path key={`${organ.slug}-${i}`} d={d}
                        fill={isHovered ? 'rgba(59, 68, 172, 0.25)' : 'rgba(59, 68, 172, 0.04)'}
                        stroke={isHovered ? 'rgba(59, 68, 172, 0.6)' : 'rgba(59, 68, 172, 0.12)'}
                        strokeWidth={isHovered ? 2.5 : 1}
                        strokeDasharray={isHovered ? '5 3' : 'none'}
                      />
                    ))}
                  </g>
                )
              })}
            </svg>
            {hovered && (
              <div className="absolute bg-white rounded-lg shadow-lg border border-gray-200 p-2.5 z-10 pointer-events-none"
                style={{ left: Math.min(mousePos.x + 14, 260), top: Math.max(mousePos.y - 10, 0) }}>
                <div className="text-[11px] font-semibold text-brand-dark whitespace-nowrap">{hovered.label}</div>
                {liveDiseases.length > 0 ? (
                  <div className="mt-1 space-y-0.5">
                    {liveDiseases.slice(0, 5).map(d => (
                      <div key={d.name} className="text-[10px] text-gray-500 flex justify-between gap-3">
                        <span>{d.name}</span><span className="font-mono text-gray-400">{d.count}</span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-[9px] text-gray-400 mt-0.5 italic">No datasets yet</div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  )
}
