import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { api, tokens } from '../api/client'
import { MOCK_MODE, SUPERUSER } from '../api/mock'
import type { TokenPair, UserOut } from '../api/types'

interface AuthCtx {
  user: UserOut | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string) => Promise<void>
  logout: () => void
  refresh: () => Promise<void>
}

const Ctx = createContext<AuthCtx | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserOut | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    if (MOCK_MODE) { setUser(SUPERUSER); return }
    if (!tokens.access) { setUser(null); return }
    try {
      const me = await api<UserOut>('/auth/me')
      setUser(me)
    } catch {
      tokens.clear()
      setUser(null)
    }
  }, [])

  useEffect(() => { refresh().finally(() => setLoading(false)) }, [refresh])

  const login = useCallback(async (email: string, password: string) => {
    const t = await api<TokenPair>('/auth/login', { method: 'POST', json: { email, password }, auth: false })
    tokens.set(t.access_token, t.refresh_token)
    await refresh()
  }, [refresh])

  const register = useCallback(async (email: string, password: string) => {
    await api('/auth/register', { method: 'POST', json: { email, password }, auth: false })
    await login(email, password)
  }, [login])

  const logout = useCallback(() => { tokens.clear(); setUser(null) }, [])

  const value = useMemo(() => ({ user, loading, login, register, logout, refresh }), [user, loading, login, register, logout, refresh])
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useAuth() {
  const v = useContext(Ctx)
  if (!v) throw new Error('useAuth must be used inside AuthProvider')
  return v
}
