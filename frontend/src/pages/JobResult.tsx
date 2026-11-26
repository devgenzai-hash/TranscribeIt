import { useEffect, useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { API_BASE, api, tokens } from '../api/client'
import type { JobOut } from '../api/types'

function fmt(t: number) {
  const s = Math.floor(t); const mm = Math.floor(s / 60); const ss = s % 60
  return `${mm.toString().padStart(2, '0')}:${ss.toString().padStart(2, '0')}`
}

export default function JobResult() {
  const { id } = useParams<{ id: string }>()
  const [job, setJob] = useState<JobOut | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const timer = useRef<number | null>(null)

  useEffect(() => {
    if (!id) return
    let alive = true
    async function tick() {
      try {
        const j = await api<JobOut>(`/jobs/${id}`)
        if (!alive) return
        setJob(j)
        if (j.status !== 'completed' && j.status !== 'failed') {
          timer.current = window.setTimeout(tick, 2000)
        }
      } catch (e: unknown) {
        setErr(e instanceof Error ? e.message : 'Failed to load job')
      }
    }
    tick()
    return () => { alive = false; if (timer.current) window.clearTimeout(timer.current) }
  }, [id])

  async function download(format: string) {
    const resp = await fetch(`${API_BASE}/jobs/${id}/export?format=${format}`, {
      headers: { Authorization: `Bearer ${tokens.access}` },
    })
    if (!resp.ok) { alert('Export failed'); return }
    const blob = await resp.blob()
    const a = document.createElement('a')
    a.href = URL.createObjectURL(blob)
    a.download = `transcript_${id}.${format}`
    a.click()
    URL.revokeObjectURL(a.href)
  }

  if (err) return <div className="card text-red-600">{err}</div>
  if (!job) return <div className="text-slate-500">Loading…</div>

  const done = job.status === 'completed'
  const failed = job.status === 'failed'

  return (
    <div className="space-y-6">
      <div className="card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-xl font-semibold">Transcription</h1>
            <p className="text-sm text-slate-500">{job.original_filename || job.source_url}</p>
          </div>
          <span className="rounded bg-slate-100 px-3 py-1 text-sm">{job.status}</span>
        </div>
        {!done && !failed && (
          <div className="mt-4 h-2 w-full overflow-hidden rounded bg-slate-100">
            <div className="h-full bg-indigo-600 transition-all" style={{ width: `${job.progress}%` }} />
          </div>
        )}
        {failed && <p className="mt-3 text-red-600">{job.error_message}</p>}
      </div>

      {done && job.result && (
        <>
          <div className="card flex flex-wrap items-center gap-2">
            <span className="text-sm text-slate-500">Export:</span>
            {['srt', 'vtt', 'txt', 'json'].map(f => (
              <button key={f} className="btn-secondary" onClick={() => download(f)}>{f.toUpperCase()}</button>
            ))}
            <button
              className="btn-secondary"
              onClick={() => navigator.clipboard.writeText(job.result?.full_text || '')}
            >Copy text</button>
          </div>

          <div className="card space-y-3">
            {job.result.segments.map((s, i) => (
              <div key={i} className="flex gap-4 border-b border-slate-100 pb-2 last:border-none">
                <div className="w-24 shrink-0 text-xs text-slate-500">
                  {fmt(s.start)} – {fmt(s.end)}
                  {s.speaker && <div className="mt-1 text-indigo-600">{s.speaker}</div>}
                </div>
                <div className="text-sm">{s.text}</div>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}
