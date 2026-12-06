import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { api, getToken, setToken, setUnauthorizedHandler } from './api'
import type { AuthUser } from './types'

interface AuthState {
  user: AuthUser | null
  /** true while validating a stored token on first load */
  loading: boolean
  login: (email: string, password: string) => Promise<AuthUser>
  logout: () => void
  /** set when a 401 cleared the session, so UI can explain it */
  sessionExpired: boolean
  clearSessionExpired: () => void
}

const Ctx = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [loading, setLoading] = useState<boolean>(() => getToken() !== null)
  const [sessionExpired, setSessionExpired] = useState(false)
  const qc = useQueryClient()

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setUser(null)
      setSessionExpired(true)
    })
    return () => setUnauthorizedHandler(null)
  }, [])

  useEffect(() => {
    if (!getToken()) return
    let cancelled = false
    api
      .me()
      .then((u) => {
        if (!cancelled) setUser(u)
      })
      .catch(() => {
        /* 401 handled globally; other errors leave us signed out */
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const res = await api.login(email, password)
    setToken(res.token)
    setUser(res.user)
    setSessionExpired(false)
    return res.user
  }, [])

  const logout = useCallback(() => {
    setToken(null)
    setUser(null)
    qc.clear()
  }, [qc])

  const value = useMemo<AuthState>(
    () => ({ user, loading, login, logout, sessionExpired, clearSessionExpired: () => setSessionExpired(false) }),
    [user, loading, login, logout, sessionExpired],
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useAuth(): AuthState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useAuth outside AuthProvider')
  return v
}
