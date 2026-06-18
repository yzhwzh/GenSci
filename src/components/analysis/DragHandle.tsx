import { useRef, useEffect } from 'react'

export default function DragHandle({
  onDrag,
}: {
  onDrag: (delta: number) => void
}) {
  const handleRef = useRef<HTMLDivElement>(null)
  const dragging = useRef(false)
  const startY = useRef(0)

  useEffect(() => {
    const el = handleRef.current
    if (!el) return

    const onDown = (e: MouseEvent) => {
      dragging.current = true
      startY.current = e.clientY
      document.body.style.cursor = 'row-resize'
      document.body.style.userSelect = 'none'
      e.preventDefault()
    }

    const onMove = (e: MouseEvent) => {
      if (!dragging.current) return
      const delta = e.clientY - startY.current
      if (Math.abs(delta) > 2) {
        onDrag(delta)
        startY.current = e.clientY
      }
    }

    const onUp = () => {
      if (dragging.current) {
        dragging.current = false
        document.body.style.cursor = ''
        document.body.style.userSelect = ''
      }
    }

    el.addEventListener('mousedown', onDown)
    window.addEventListener('mousemove', onMove)
    window.addEventListener('mouseup', onUp)
    return () => {
      el.removeEventListener('mousedown', onDown)
      window.removeEventListener('mousemove', onMove)
      window.removeEventListener('mouseup', onUp)
    }
  }, [onDrag])

  return (
    <div
      ref={handleRef}
      className="shrink-0 h-[5px] cursor-row-resize bg-gray-100 hover:bg-blue-300 active:bg-blue-400 transition-colors border-t border-b border-gray-200"
      title="Drag to resize"
    />
  )
}
