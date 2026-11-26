// Thin fetch wrapper with auth + auto-refresh.
import { MOCK_MODE, mockApi } from './mock'

export const API_BASE = '/api/v1'

const TOKEN_KEY = 'ti.access'
const REFRESH_KEY = 'ti.refresh'

export const tokens = {
  get access() { return localStorage.getItem(TOKEN_KEY) },
  get refresh() { return localStorage.getItem(REFRESH_KEY) },
  set(access: string, refresh: string) {
    localStorage.setItem(TOKEN_KEY, access)
    localStorage.setItem(REFRESH_KEY, refresh)
  },
  clear() {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(REFRESH_KEY)
  },
}

class HTTPError extends Error {
  status: number
  body: unknown
  constructor(status: number, message: string, body?: unknown) {
    super(message)
    this.status = status
    this.body = body
  }
}

async function tryRefresh(): Promise<boolean> {
  const r = tokens.refresh
  if (!r) return false
  const resp = await fetch(`${API_BASE}/auth/refresh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ refresh_token: r }),
  })
  if (!resp.ok) { tokens.clear(); return false }
  const data = await resp.json()
  tokens.set(data.access_token, data.refresh_token)
  return true
}

export interface RequestOptions extends RequestInit {
  json?: unknown
  auth?: boolean
}

export async function api<T = unknown>(path: string, opts: RequestOptions = {}): Promise<T> {
  if (MOCK_MODE) return Promise.resolve(mockApi<T>(path, opts))
  const { json, auth = true, headers, ...rest } = opts
  const init: RequestInit = { ...rest, headers: { ...(headers || {}) } as Record<string, string> }
  if (json !== undefined) {
    init.body = JSON.stringify(json)
    ;(init.headers as Record<string, string>)['Content-Type'] = 'application/json'
  }
  if (auth && tokens.access) {
    ;(init.headers as Record<string, string>)['Authorization'] = `Bearer ${tokens.access}`
  }
  let resp = await fetch(`${API_BASE}${path}`, init)
  if (resp.status === 401 && auth && (await tryRefresh())) {
    ;(init.headers as Record<string, string>)['Authorization'] = `Bearer ${tokens.access}`
    resp = await fetch(`${API_BASE}${path}`, init)
  }
  if (!resp.ok) {
    let body: unknown
    try { body = await resp.json() } catch { body = await resp.text() }
    throw new HTTPError(resp.status, `HTTP ${resp.status}`, body)
  }
  if (resp.status === 204) return undefined as T
  const ct = resp.headers.get('content-type') || ''
  return (ct.includes('application/json') ? await resp.json() : await resp.text()) as T
}

export async function apiUpload<T = unknown>(
  path: string, form: FormData,
): Promise<T> {
  if (MOCK_MODE) return Promise.resolve(mockApi<T>(path, { method: 'POST' }))
  const init: RequestInit = { method: 'POST', body: form, headers: {} }
  if (tokens.access) (init.headers as Record<string, string>)['Authorization'] = `Bearer ${tokens.access}`
  let resp = await fetch(`${API_BASE}${path}`, init)
  if (resp.status === 401 && (await tryRefresh())) {
    ;(init.headers as Record<string, string>)['Authorization'] = `Bearer ${tokens.access}`
    resp = await fetch(`${API_BASE}${path}`, init)
  }
  if (!resp.ok) {
    let body: unknown
    try { body = await resp.json() } catch { body = await resp.text() }
    throw new HTTPError(resp.status, `HTTP ${resp.status}`, body)
  }
  return (await resp.json()) as T
}

export { HTTPError }
