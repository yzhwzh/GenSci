import { useRef, useEffect, useState } from 'react'
import { Loader2, Bot, User, AlertCircle } from 'lucide-react'
import SkillResultCard from './SkillResultCard'
import DragHandle from './DragHandle'
import type { ChatMessage, ToolResult } from '../../api/types'

export default function ChatPanel({
  messages,
  loading,
  error,
  toolResults,
}: {
  messages: ChatMessage[]
  loading: boolean
  error: string | null
  toolResults: ToolResult[]
}) {
  const endRef = useRef<HTMLDivElement>(null)
  const [resultsH, setResultsH] = useState(250)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, toolResults])

  return (
    <div className="h-full flex flex-col">
      {/* Messages area */}
      <div className="flex-1 overflow-y-auto space-y-2 px-3 py-2">
        {messages.filter(m => m.role !== 'system').map((msg, i) => (
          <div key={i} className={`flex items-start gap-2 ${msg.role === 'user' ? 'justify-end' : ''}`}>
            {msg.role !== 'user' && <Bot className="w-4 h-4 text-blue-400 mt-0.5 shrink-0" />}
            <div className={`max-w-[85%] rounded-lg px-3 py-2 ${msg.role === 'user' ? 'bg-blue-500 text-white' : 'bg-gray-100 text-gray-700'}`}>
              <p className="text-[11px] leading-relaxed whitespace-pre-wrap">{msg.content}</p>
            </div>
            {msg.role === 'user' && <User className="w-4 h-4 text-gray-400 mt-0.5 shrink-0" />}
          </div>
        ))}

        {loading && (
          <div className="flex items-center gap-2 text-gray-400 px-1">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span className="text-[10px]">Analyzing...</span>
          </div>
        )}

        {error && (
          <div className="flex items-start gap-2 text-red-500 bg-red-50 rounded-lg px-3 py-2">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <p className="text-[11px]">{error}</p>
          </div>
        )}

        <div ref={endRef} />
      </div>

      {/* Tool Results — resizable via drag handle */}
      {toolResults.length > 0 && (
        <>
          <DragHandle onDrag={(d) => setResultsH(prev => Math.max(80, Math.min(600, prev - d)))} />
          <div className="shrink-0 border-t border-gray-100 overflow-y-auto space-y-1.5 px-3 py-1.5" style={{ height: resultsH }}>
            {toolResults.map((tr, i) => (
              <SkillResultCard key={i} result={tr} />
            ))}
          </div>
        </>
      )}
    </div>
  )
}
