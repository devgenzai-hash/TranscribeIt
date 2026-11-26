import { useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { SearchHit } from '../api/types'

interface Resp { hits: SearchHit[] }

export default function Search() {
  const [q, setQ] = useState('')
  const [hits, setHits] = useState<SearchHit[] | null>(null)
  const [busy, setBusy] = useState(false)

  async function run(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true)
    try {
      const r = await api<Resp>('/search', { method: 'POST', json: { query: q, top_k: 20 } })
      setHits(r.hits)
    } finally { setBusy(false) }
  }

  return (
    <div className="space-y-6">
      <form onSubmit={run} className="card flex gap-3">
        <input className="input flex-1" placeholder="Search across your transcriptions…" value={q} onChange={e => setQ(e.target.value)} required />
        <button className="btn-primary" disabled={busy}>{busy ? 'Searching…' : 'Search'}</button>
      </form>
      {hits && (
        <div className="card space-y-3">
          {hits.length === 0 ? <p className="text-slate-500">No matches.</p> : hits.map((h, i) => (
            <div key={i} className="border-b border-slate-100 pb-2 last:border-none">
              <div className="flex items-center justify-between text-xs text-slate-500">
                <Link className="text-indigo-600 hover:underline" to={`/jobs/${h.job_id}`}>Job {h.job_id.slice(0, 8)}</Link>
                <span>{Math.round(h.score * 100)}% match · {Math.round(h.start_time)}s–{Math.round(h.end_time)}s</span>
              </div>
              <p className="mt-1 text-sm">{h.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
