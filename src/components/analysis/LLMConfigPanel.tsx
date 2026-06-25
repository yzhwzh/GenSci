import { useState } from 'react'
import type { LLMConfig } from '../../api/types'

const PRESET_MODELS = [
  { group: 'DeepSeek', models: ['deepseek-chat', 'deepseek-reasoner'] },
  { group: 'OpenAI', models: ['gpt-4o', 'gpt-4o-mini', 'gpt-4.1', 'o3', 'o4-mini'] },
  { group: 'Anthropic', models: ['claude-sonnet-4-6', 'claude-opus-4-8', 'claude-haiku-4-5'] },
  { group: 'Qwen', models: ['qwen-plus', 'qwen-max', 'qwen-turbo', 'qwen3-235b-a22b'] },
  { group: 'Ollama', models: ['ollama/llama3', 'ollama/qwen2.5', 'ollama/deepseek-r1', 'ollama/mistral'] },
  { group: 'Other', models: ['moonshot-v1', 'glm-4-plus', 'glm-4-air'] },
]

const ALL_MODELS = PRESET_MODELS.flatMap(g => g.models)

export default function LLMConfigPanel({
  config,
  onChange,
}: {
  config: LLMConfig
  onChange: (c: LLMConfig) => void
}) {
  const [showDropdown, setShowDropdown] = useState(false)
  const [filter, setFilter] = useState('')

  const filtered = filter.trim()
    ? ALL_MODELS.filter(m => m.toLowerCase().includes(filter.toLowerCase()))
    : ALL_MODELS

  return (
    <div className="space-y-2.5 p-3 bg-gray-50 rounded-lg border border-gray-200">
      <div className="text-[11px] font-semibold text-gray-500 uppercase tracking-wider mb-2">LLM Configuration</div>

      {/* Model — text input with dropdown preset picker */}
      <div className="relative">
        <label className="text-[10px] font-medium text-gray-400 block mb-0.5">Model</label>
        <div className="flex gap-1.5">
          <div className="relative flex-1">
            <input type="text" value={config.model}
              onChange={(e) => onChange({ ...config, model: e.target.value })}
              onFocus={() => setShowDropdown(true)}
              onBlur={() => setTimeout(() => setShowDropdown(false), 200)}
              placeholder="deepseek-chat"
              className="w-full text-xs border border-gray-200 rounded px-2 py-1.5 bg-white text-gray-700 outline-none focus:border-blue-400 placeholder:text-gray-300 font-mono" />
            {showDropdown && (
              <div className="absolute z-20 top-full mt-1 left-0 right-0 bg-white border border-gray-200 rounded-lg shadow-lg max-h-48 overflow-y-auto">
                <div className="p-1.5 border-b border-gray-100">
                  <input type="text" value={filter} onChange={(e) => setFilter(e.target.value)}
                    placeholder="Search models..."
                    className="w-full text-[10px] border border-gray-200 rounded px-2 py-1 outline-none focus:border-blue-400" />
                </div>
                {filtered.map(m => (
                  <button key={m} onMouseDown={(e) => { e.preventDefault(); onChange({ ...config, model: m }); setShowDropdown(false); setFilter('') }}
                    className={`w-full text-left text-xs px-2.5 py-1.5 ${config.model === m ? 'bg-blue-50 text-blue-600 font-medium' : 'text-gray-600 hover:bg-gray-50'}`}>
                    <span className="font-mono text-[11px]">{m}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        </div>
        {/* Quick preset chips */}
        <div className="flex flex-wrap gap-1 mt-1">
          {PRESET_MODELS.slice(0, 5).map(g => (
            <button key={g.group} onClick={() => onChange({ ...config, model: g.models[0] })}
              className={`text-[9px] px-1.5 py-0.5 rounded border transition-colors ${
                g.models.includes(config.model)
                  ? 'bg-blue-50 border-blue-200 text-blue-600'
                  : 'bg-gray-50 border-gray-200 text-gray-400 hover:bg-gray-100'
              }`}>
              {g.group}
            </button>
          ))}
        </div>
      </div>

      {/* API Key */}
      <div>
        <label className="text-[10px] font-medium text-gray-400 block mb-0.5">API Key</label>
        <input type="password" value={config.apiKey} onChange={(e) => onChange({ ...config, apiKey: e.target.value })}
          placeholder="sk-..."
          className="w-full text-xs border border-gray-200 rounded px-2 py-1.5 bg-white text-gray-700 outline-none focus:border-blue-400 placeholder:text-gray-300" />
      </div>

      {/* Base URL */}
      <div>
        <label className="text-[10px] font-medium text-gray-400 block mb-0.5">Base URL</label>
        <input type="text" value={config.baseUrl} onChange={(e) => onChange({ ...config, baseUrl: e.target.value })}
          placeholder="https://api.deepseek.com"
          className="w-full text-xs border border-gray-200 rounded px-2 py-1.5 bg-white text-gray-700 outline-none focus:border-blue-400 placeholder:text-gray-300 font-mono" />
        <p className="text-[9px] text-gray-400 mt-0.5">Ollama 本地用: http://localhost:11434/v1</p>
      </div>

      {/* Temperature */}
      <div>
        <label className="text-[10px] font-medium text-gray-400 block mb-0.5">Temperature: {config.temperature.toFixed(1)}</label>
        <input type="range" min="0" max="1.5" step="0.1" value={config.temperature}
          onChange={(e) => onChange({ ...config, temperature: parseFloat(e.target.value) })}
          className="w-full accent-blue-500" />
      </div>
    </div>
  )
}
