import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { APIKeyCreateResponse, APIKeyOut } from '../api/types'

export default function APIKeys() {
  const [keys, setKeys] = useState<APIKeyOut[]>([])
  const [name, setName] = useState('')
  const [newKey, setNewKey] = useState<string | null>(null)

  async function load() { setKeys(await api<APIKeyOut[]>('/keys')) }
  useEffect(() => { load() }, [])

  async function create(e: React.FormEvent) {
    e.preventDefault()
    const r = await api<APIKeyCreateResponse>('/keys', { method: 'POST', json: { name } })
    setNewKey(r.key); setName(''); load()
  }

  async function revoke(id: string) {
    if (!confirm('Revoke this key? This cannot be undone.')) return
    await api(`/keys/${id}`, { method: 'DELETE' }); load()
  }

  return (
    <div className="space-y-6">
      <form onSubmit={create} className="card flex flex-wrap items-end gap-3">
        <div className="flex-1">
          <label className="label">Create new API key</label>
          <input className="input" placeholder="Key name (e.g. My App)" required value={name} onChange={e => setName(e.target.value)} />
        </div>
        <button className="btn-primary">Create</button>
      </form>

      {newKey && (
        <div className="card border-yellow-300 bg-yellow-50">
          <p className="font-medium">Your new API key (shown ONCE — copy now):</p>
          <code className="mt-2 block break-all rounded bg-white p-2 text-sm">{newKey}</code>
          <button className="btn-secondary mt-2" onClick={() => { navigator.clipboard.writeText(newKey); setNewKey(null) }}>Copy & dismiss</button>
        </div>
      )}

      <div className="card">
        <h2 className="mb-3 text-lg font-semibold">Your keys</h2>
        {keys.length === 0 ? <p className="text-slate-500">No keys yet.</p> : (
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-slate-500">
                <th className="py-2">Name</th><th>Prefix</th><th>Created</th><th>Last used</th><th>Status</th><th></th>
              </tr>
            </thead>
            <tbody>
              {keys.map(k => (
                <tr key={k.id} className="border-t border-slate-100">
                  <td className="py-2">{k.name}</td>
                  <td><code>{k.key_prefix}…</code></td>
                  <td>{new Date(k.created_at).toLocaleString()}</td>
                  <td>{k.last_used_at ? new Date(k.last_used_at).toLocaleString() : '—'}</td>
                  <td>{k.is_active ? 'active' : 'revoked'}</td>
                  <td>{k.is_active && <button className="btn-danger" onClick={() => revoke(k.id)}>Revoke</button>}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  )
}
