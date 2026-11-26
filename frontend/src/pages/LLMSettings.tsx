import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { LLMConfigOut, LLMProvidersOut } from '../api/types'

const DEFAULTS: Record<string, { base_url: string; model: string }> = {
  nvidia: { base_url: 'https://integrate.api.nvidia.com/v1', model: 'meta/llama-3.1-8b-instruct' },
  openai: { base_url: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  openrouter: { base_url: 'https://openrouter.ai/api/v1', model: 'meta-llama/llama-3.1-8b-instruct' },
  ollama: { base_url: 'http://localhost:11434/v1', model: 'llama3.1' },
  llamacpp: { base_url: 'http://localhost:8080/v1', model: 'default' },
}

export default function LLMSettings() {
  const [providers, setProviders] = useState<string[]>([])
  const [cfg, setCfg] = useState<LLMConfigOut | null>(null)
  const [apiKey, setApiKey] = useState('')
  const [provider, setProvider] = useState('nvidia')
  const [baseUrl, setBaseUrl] = useState('')
  const [model, setModel] = useState('')
  const [temperature, setTemperature] = useState(0.7)
  const [maxTokens, setMaxTokens] = useState(4096)
  const [testResult, setTestResult] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    api<LLMProvidersOut>('/llm/providers').then(p => setProviders(p.available))
    api<LLMConfigOut>('/llm/config').then(c => {
      setCfg(c)
      setProvider(c.provider)
      setBaseUrl(c.base_url || '')
      setModel(c.model)
      setTemperature(c.temperature)
      setMaxTokens(c.max_tokens)
    })
  }, [])

  function onProviderChange(p: string) {
    setProvider(p)
    const d = DEFAULTS[p]
    if (d) { setBaseUrl(d.base_url); setModel(d.model) }
  }

  async function save(e: React.FormEvent) {
    e.preventDefault()
    setSaved(false); setTestResult(null)
    const body: Record<string, unknown> = {
      provider, base_url: baseUrl || null, model, temperature, max_tokens: maxTokens,
    }
    if (apiKey) body.api_key = apiKey
    const updated = await api<LLMConfigOut>('/llm/config', { method: 'PUT', json: body })
    setCfg(updated); setApiKey(''); setSaved(true)
  }

  async function test() {
    setTestResult('Testing…')
    const r = await api<{ ok: boolean; error?: string; model?: string }>('/llm/test', {
      method: 'POST',
      json: { provider, api_key: apiKey || undefined, base_url: baseUrl || undefined, model: model || undefined },
    })
    setTestResult(r.ok ? `OK — ${r.model}` : `Failed — ${r.error}`)
  }

  return (
    <form onSubmit={save} className="card mx-auto max-w-2xl space-y-4">
      <h1 className="text-xl font-semibold">LLM Provider Settings</h1>
      {cfg && <p className="text-sm text-slate-500">Current: {cfg.provider} / {cfg.model} {cfg.has_api_key ? '· API key saved' : ''}</p>}

      <div>
        <label className="label">Provider</label>
        <select className="input" value={provider} onChange={e => onProviderChange(e.target.value)}>
          {providers.map(p => <option key={p} value={p}>{p}</option>)}
        </select>
      </div>

      <div>
        <label className="label">API key {provider === 'ollama' || provider === 'llamacpp' ? '(not required)' : ''}</label>
        <input className="input" type="password" autoComplete="off" placeholder={cfg?.has_api_key ? '•••••••• (leave blank to keep)' : ''} value={apiKey} onChange={e => setApiKey(e.target.value)} />
      </div>

      <div>
        <label className="label">Base URL</label>
        <input className="input" value={baseUrl} onChange={e => setBaseUrl(e.target.value)} />
      </div>

      <div>
        <label className="label">Model</label>
        <input className="input" value={model} onChange={e => setModel(e.target.value)} required />
      </div>

      <div className="grid grid-cols-2 gap-4">
        <div>
          <label className="label">Temperature</label>
          <input className="input" type="number" min={0} max={2} step={0.1} value={temperature} onChange={e => setTemperature(parseFloat(e.target.value))} />
        </div>
        <div>
          <label className="label">Max tokens</label>
          <input className="input" type="number" min={1} max={32000} value={maxTokens} onChange={e => setMaxTokens(parseInt(e.target.value, 10))} />
        </div>
      </div>

      <div className="flex gap-2">
        <button type="button" className="btn-secondary" onClick={test}>Test connection</button>
        <button type="submit" className="btn-primary">Save</button>
      </div>
      {testResult && <p className="text-sm">{testResult}</p>}
      {saved && <p className="text-sm text-green-600">Saved.</p>}
    </form>
  )
}
