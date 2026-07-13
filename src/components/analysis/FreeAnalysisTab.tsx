import { useState, useCallback, useRef } from 'react'
import { Settings2, Trash2, Send, StopCircle } from 'lucide-react'
import LLMConfigPanel from './LLMConfigPanel'
import ChatPanel from './ChatPanel'
import SkillCards from './SkillCards'
import DragHandle from './DragHandle'
import { sendChatMessageStreaming } from '../../api/analysis'
import type { ChatMessage, LLMConfig, ToolResult } from '../../api/types'

const DEFAULT_CONFIG: LLMConfig = {
  model: 'deepseek-chat',
  apiKey: '',
  baseUrl: 'https://api.deepseek.com',
  temperature: 0.7,
}

function loadConfig(): LLMConfig {
  try {
    const saved = localStorage.getItem('gensci_llm_config')
    if (saved) return { ...DEFAULT_CONFIG, ...JSON.parse(saved) }
  } catch { /* ignore */ }
  return DEFAULT_CONFIG
}

export default function FreeAnalysisTab({ realPath }: { realPath: string }) {
  const [config, setConfig] = useState<LLMConfig>(loadConfig)
  const [showConfig, setShowConfig] = useState(false)
  const [input, setInput] = useState('')
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [skillsH, setSkillsH] = useState(280)
  const abortRef = useRef<AbortController | null>(null)

  const saveConfig = useCallback((c: LLMConfig) => {
    setConfig(c)
    try { localStorage.setItem('gensci_llm_config', JSON.stringify(c)) } catch { /* ignore */ }
  }, [])

  const handleSend = useCallback(async (text: string) => {
    if (!realPath) { setError('Dataset path not available.'); return }
    if (!config.apiKey) { setError('Please configure your API key in LLM Settings.'); return }

    const userMsg: ChatMessage = { role: 'user', content: text }
    const updatedMessages = [...messages, userMsg]
    setMessages(updatedMessages)
    setLoading(true)
    setError(null)

    // Add placeholder assistant message for streaming
    setMessages(prev => [...prev, { role: 'assistant', content: '', tool_results: [] }])

    const toolResults: ToolResult[] = []

    try {
      await sendChatMessageStreaming(updatedMessages, realPath, config, (event, data) => {
        if (event === 'message') {
          const d = data as { content: string }
          if (d.content) {
            setMessages(prev => {
              const next = [...prev]
              const last = next[next.length - 1]
              if (last && last.role === 'assistant') {
                next[next.length - 1] = { ...last, content: last.content + d.content }
              }
              return next
            })
          }
        } else if (event === 'tool_result') {
          const d = data as ToolResult
          toolResults.push(d)
          setMessages(prev => {
            const next = [...prev]
            const last = next[next.length - 1]
            if (last && last.role === 'assistant') {
              next[next.length - 1] = { ...last, tool_results: [...toolResults] }
            }
            return next
          })
        } else if (event === 'error') {
          const d = data as { error: string }
          setError(d.error || 'An error occurred')
        }
      })
    } catch (err: unknown) {
      if (err instanceof Error && err.name !== 'AbortError') setError(err.message)
    } finally {
      setLoading(false)
      abortRef.current = null
    }
  }, [realPath, config, messages])

  const handleStop = useCallback(() => { abortRef.current?.abort(); setLoading(false) }, [])

  const handleClear = useCallback(() => {
    setMessages([]); setError(null)
  }, [])

  const handleInputSend = () => {
    const msg = input.trim()
    if (!msg || loading) return
    handleSend(msg)
    setInput('')
  }

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleInputSend() }
  }

  const hasChat = messages.length > 0

  return (
    <div className="h-full flex flex-col bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
      <div className="flex items-center justify-between px-3 py-1.5 border-b border-gray-100 shrink-0">
        <div className="flex items-center gap-2">
          <button onClick={() => setShowConfig(!showConfig)}
            className={`flex items-center gap-1 text-[10px] px-2 py-1 rounded transition-colors ${
              showConfig ? 'bg-blue-50 text-blue-600' : 'text-gray-400 hover:text-gray-600 hover:bg-gray-50'
            }`}>
            <Settings2 className="w-3 h-3" />{showConfig ? 'Hide Config' : 'LLM Settings'}
          </button>
          {hasChat && (
            <button onClick={handleClear}
              className="flex items-center gap-1 text-[10px] text-gray-400 hover:text-red-500 px-2 py-1 rounded hover:bg-gray-50 transition-colors">
              <Trash2 className="w-3 h-3" />Clear
            </button>
          )}
        </div>
        <div className="text-[10px] text-gray-400 font-mono">{config.model}</div>
      </div>

      {showConfig && (
        <div className="shrink-0 border-b border-gray-100 px-3 py-2 bg-gray-50/50">
          <LLMConfigPanel config={config} onChange={saveConfig} />
        </div>
      )}

      {!realPath ? (
        <div className="flex-1 flex items-center justify-center text-sm text-gray-400">Select a dataset to begin analysis.</div>
      ) : (
        <div className="flex-1 min-h-0 flex flex-col">
          <div className="overflow-y-auto shrink-0" style={{ height: hasChat ? skillsH : '100%' }}>
            <div className="px-3 py-3">
              <SkillCards onSelectExample={(ex) => { handleSend(ex); setInput('') }} />
            </div>
          </div>

          {hasChat && (
            <DragHandle onDrag={(d) => setSkillsH(prev => Math.max(120, Math.min(window.innerHeight * 0.7, prev + d)))} />
          )}

          {hasChat && (
            <div className="flex-1 min-h-0">
              <ChatPanel messages={messages} loading={loading} error={error} />
            </div>
          )}
        </div>
      )}

      <div className="shrink-0 border-t border-gray-200 bg-white px-3 py-2">
        <div className="flex items-end gap-2">
          <textarea value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={handleKeyDown}
            placeholder="Ask a question about your data..." rows={1}
            className="flex-1 text-xs border border-gray-200 rounded-lg px-3 py-2 outline-none focus:border-blue-400 resize-none placeholder:text-gray-300 max-h-20" />
          {loading ? (
            <button onClick={handleStop}
              className="flex items-center gap-1 text-[10px] bg-red-50 text-red-500 px-2.5 py-2 rounded-lg hover:bg-red-100 transition-colors shrink-0">
              <StopCircle className="w-3.5 h-3.5" /> Stop
            </button>
          ) : (
            <button onClick={handleInputSend} disabled={!input.trim()}
              className="flex items-center gap-1 text-[10px] bg-blue-500 text-white px-2.5 py-2 rounded-lg hover:bg-blue-600 disabled:opacity-30 disabled:cursor-not-allowed transition-colors shrink-0">
              <Send className="w-3.5 h-3.5" /> Send
            </button>
          )}
        </div>
      </div>
    </div>
  )
}
