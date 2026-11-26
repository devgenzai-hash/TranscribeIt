import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, apiUpload } from '../api/client'
import type { JobOut } from '../api/types'

export default function Transcribe() {
  const nav = useNavigate()
  const [mode, setMode] = useState<'url' | 'upload'>('url')
  const [url, setUrl] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [language, setLanguage] = useState('')
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  async function submit(e: React.FormEvent) {
    e.preventDefault()
    setErr(null); setBusy(true)
    try {
      let job: JobOut
      if (mode === 'url') {
        job = await api<JobOut>('/transcribe', { method: 'POST', json: { url, language: language || null } })
      } else {
        if (!file) throw new Error('Choose a file first')
        const form = new FormData()
        form.append('file', file)
        if (language) form.append('language', language)
        job = await apiUpload<JobOut>('/transcribe/upload', form)
      }
      nav(`/jobs/${job.id}`)
    } catch (e: unknown) {
      const m = e instanceof Error ? e.message : 'Failed to start transcription'
      setErr(m)
    } finally { setBusy(false) }
  }

  return (
    <form onSubmit={submit} className="card mx-auto max-w-2xl space-y-5">
      <h1 className="text-xl font-semibold">New transcription</h1>

      <div className="flex gap-2">
        <button type="button" className={mode === 'url' ? 'btn-primary' : 'btn-secondary'} onClick={() => setMode('url')}>From URL</button>
        <button type="button" className={mode === 'upload' ? 'btn-primary' : 'btn-secondary'} onClick={() => setMode('upload')}>Upload file</button>
      </div>

      {mode === 'url' ? (
        <div>
          <label className="label">Video / audio URL</label>
          <input
            className="input"
            placeholder="https://youtube.com/watch?v=…"
            type="url"
            required
            value={url}
            onChange={e => setUrl(e.target.value)}
          />
          <p className="mt-1 text-xs text-slate-500">YouTube, Instagram, Reddit, TikTok, Vimeo, Google Drive, Dropbox, direct URLs…</p>
        </div>
      ) : (
        <div>
          <label className="label">Media file</label>
          <input
            className="input"
            type="file"
            accept=".mp4,.mkv,.avi,.webm,.mov,.flv,.wmv,.m4v,.3gp,.ogv,.ts,.mp3,.wav,.flac,.ogg,.m4a,.aac,.wma,.opus,.amr,.aiff"
            onChange={e => setFile(e.target.files?.[0] ?? null)}
            required
          />
          {file && <p className="mt-1 text-xs text-slate-500">{file.name} — {(file.size / (1024 * 1024)).toFixed(1)} MB</p>}
        </div>
      )}

      <div>
        <label className="label">Language (optional)</label>
        <input className="input" placeholder="auto-detect (or ISO code like 'en')" value={language} onChange={e => setLanguage(e.target.value)} maxLength={8} />
      </div>

      {err && <p className="text-sm text-red-600">{err}</p>}

      <button className="btn-primary w-full" disabled={busy}>{busy ? 'Submitting…' : 'Transcribe'}</button>
    </form>
  )
}
