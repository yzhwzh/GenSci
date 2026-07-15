import { useRef, useEffect } from 'react'

interface Props {
  gene1Name: string
  gene2Name: string
  gene1Max: number
  gene2Max: number
  /** Grid size in logical pixels; overall canvas scales proportionally (default 130) */
  gridSize?: number
}

function _blendColor(rNorm: number, gNorm: number): string {
  if (rNorm < 0.015 && gNorm < 0.015) return '#ededed'
  const r = Math.round(51 + rNorm * 204)
  const g = Math.round(51 + gNorm * 204)
  return `rgb(${r},${g},51)`
}

export default function DualGeneColorMap({ gene1Name, gene2Name, gene1Max, gene2Max, gridSize = 130 }: Props) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const s = gridSize / 130 // scale factor relative to base size

  const GRID = Math.max(60, gridSize)
  const ML = Math.round(38 * s)
  const MB = Math.round(34 * s)
  const MT = Math.round(16 * s)
  const MR = Math.round(18 * s)
  const CW = ML + GRID + MR
  const CH = MT + GRID + MB
  const FONT_SIZE = Math.max(8, Math.round(10 * s))
  const TICK_LEN = Math.max(3, Math.round(5 * s))

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return
    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const dpr = window.devicePixelRatio || 1
    canvas.width = CW * dpr
    canvas.height = CH * dpr
    ctx.scale(dpr, dpr)

    // ── Background ──
    ctx.fillStyle = '#fff'
    ctx.fillRect(0, 0, CW, CH)

    // ── Color grid ──
    const gx0 = ML, gy0 = MT
    for (let px = 0; px < GRID; px++) {
      for (let py = 0; py < GRID; py++) {
        const rNorm = px / GRID
        const gNorm = (GRID - 1 - py) / GRID
        ctx.fillStyle = _blendColor(rNorm, gNorm)
        ctx.fillRect(gx0 + px, gy0 + py, 1, 1)
      }
    }

    // ── Grid border ──
    ctx.strokeStyle = '#d1d5db'
    ctx.lineWidth = 0.5
    ctx.strokeRect(gx0 - 0.5, gy0 - 0.5, GRID + 1, GRID + 1)

    // ── Tick marks & labels ──
    ctx.fillStyle = '#666'
    ctx.font = `${FONT_SIZE}px sans-serif`
    ctx.textAlign = 'right'
    ctx.textBaseline = 'middle'

    // Gene2 ticks (left side, 3 ticks: 0 / half / max)
    const g2Ticks = [
      { val: gene2Max, label: gene2Max > 0 ? gene2Max.toFixed(1) : '0', y: gy0 },
      { val: gene2Max / 2, label: gene2Max > 0 ? (gene2Max / 2).toFixed(1) : '—', y: gy0 + GRID / 2 },
      { val: 0, label: '0', y: gy0 + GRID },
    ]
    for (const t of g2Ticks) {
      ctx.fillText(t.label, gx0 - 6, t.y)
      ctx.strokeStyle = '#bbb'
      ctx.lineWidth = 0.5
      ctx.beginPath(); ctx.moveTo(gx0 - TICK_LEN, t.y); ctx.lineTo(gx0, t.y); ctx.stroke()
    }

    // Gene1 ticks (bottom, 3 ticks)
    const g1Ticks = [
      { val: 0, label: '0', x: gx0 },
      { val: gene1Max / 2, label: gene1Max > 0 ? (gene1Max / 2).toFixed(1) : '—', x: gx0 + GRID / 2 },
      { val: gene1Max, label: gene1Max > 0 ? gene1Max.toFixed(1) : '0', x: gx0 + GRID },
    ]
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    for (const t of g1Ticks) {
      ctx.fillText(t.label, t.x, gy0 + GRID + 4)
      ctx.strokeStyle = '#bbb'
      ctx.lineWidth = 0.5
      ctx.beginPath(); ctx.moveTo(t.x, gy0 + GRID); ctx.lineTo(t.x, gy0 + GRID + TICK_LEN); ctx.stroke()
    }

    // ── Axis labels ──
    ctx.fillStyle = '#888'
    ctx.font = `bold ${FONT_SIZE}px sans-serif`

    // Gene2 (left, rotated)
    ctx.save()
    ctx.translate(Math.round(11 * s), gy0 + GRID / 2)
    ctx.rotate(-Math.PI / 2)
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    const maxNameLen = Math.round(16 * s)
    ctx.fillText(gene2Name.length > maxNameLen ? gene2Name.slice(0, maxNameLen - 2) + '…' : gene2Name, 0, 0)
    ctx.restore()

    // Gene1 (bottom center, below tick labels)
    ctx.textAlign = 'center'
    ctx.textBaseline = 'top'
    const g1Label = gene1Name.length > maxNameLen ? gene1Name.slice(0, maxNameLen - 2) + '…' : gene1Name
    ctx.fillText(g1Label, gx0 + GRID / 2, gy0 + GRID + 4 + FONT_SIZE + 2)
  }, [gene1Name, gene2Name, gene1Max, gene2Max, GRID, ML, MB, MT, CW, CH, FONT_SIZE, TICK_LEN, s])

  return (
    <div className="bg-white/95 rounded-lg border border-gray-200 shadow-md backdrop-blur-sm select-none inline-block leading-none">
      <canvas
        ref={canvasRef}
        style={{ width: CW, height: CH, display: 'block' }}
      />
    </div>
  )
}
