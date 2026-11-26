import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { JobListOut, UsageOut } from '../api/types'

function pct(used: number, limit: number) {
  return Math.min(100, Math.round((used / Math.max(limit, 1)) * 100))
}

export default function Dashboard() {
  const [usage, setUsage] = useState<UsageOut | null>(null)
  const [jobs, setJobs] = useState<JobListOut | null>(null)

  useEffect(() => {
    api<UsageOut>('/usage').then(setUsage).catch(() => setUsage(null))
    api<JobListOut>('/jobs?page=1&page_size=10').then(setJobs).catch(() => setJobs(null))
  }, [])

  return (
    <div className="space-y-8">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Dashboard</h1>
        <Link to="/transcribe" className="btn-primary">New transcription</Link>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <div className="card">
          <h2 className="mb-2 text-sm font-medium text-slate-500">Transcriptions used</h2>
          {usage ? (
            <>
              <div className="text-2xl font-semibold">{usage.transcriptions_used} / {usage.transcriptions_limit}</div>
              <div className="mt-3 h-2 w-full overflow-hidden rounded bg-slate-100">
                <div className="h-full bg-indigo-600" style={{ width: `${pct(usage.transcriptions_used, usage.transcriptions_limit)}%` }} />
              </div>
            </>
          ) : <p className="text-slate-400">—</p>}
        </div>
        <div className="card">
          <h2 className="mb-2 text-sm font-medium text-slate-500">Minutes used</h2>
          {usage ? (
            <>
              <div className="text-2xl font-semibold">{usage.minutes_used.toFixed(1)} / {usage.minutes_limit}</div>
              <div className="mt-3 h-2 w-full overflow-hidden rounded bg-slate-100">
                <div className="h-full bg-indigo-600" style={{ width: `${pct(usage.minutes_used, usage.minutes_limit)}%` }} />
              </div>
            </>
          ) : <p className="text-slate-400">—</p>}
        </div>
      </div>

      <div className="card">
        <h2 className="mb-4 text-lg font-semibold">Recent jobs</h2>
        {!jobs ? <p className="text-slate-400">Loading…</p> : jobs.items.length === 0 ? (
          <p className="text-slate-500">No transcriptions yet. <Link to="/transcribe" className="text-indigo-600 hover:underline">Create one</Link>.</p>
        ) : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-slate-500">
                <th className="py-2">Created</th>
                <th>Source</th>
                <th>Duration</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {jobs.items.map(j => (
                <tr key={j.id} className="border-t border-slate-100">
                  <td className="py-2">{new Date(j.created_at).toLocaleString()}</td>
                  <td className="max-w-xs truncate">{j.original_filename || j.source_url || '—'}</td>
                  <td>{j.duration_seconds ? `${Math.round(j.duration_seconds / 60)} min` : '—'}</td>
                  <td><span className="rounded bg-slate-100 px-2 py-0.5 text-xs">{j.status}</span></td>
                  <td><Link className="text-indigo-600 hover:underline" to={`/jobs/${j.id}`}>Open</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
