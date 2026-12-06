import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { readStored, writeStored } from './storage'

const K_CONF = 'roadeye.settings.confidence'
const K_DEMO = 'roadeye.settings.includeDemo'

interface SettingsState {
  /** null = use server default from /meta */
  confidence: number | null
  includeDemo: boolean
  setConfidence: (v: number | null) => void
  setIncludeDemo: (v: boolean) => void
}

const Ctx = createContext<SettingsState | null>(null)

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [confidence, setConf] = useState<number | null>(() => {
    const raw = readStored(K_CONF)
    const n = raw === null ? NaN : Number(raw)
    return Number.isFinite(n) ? n : null
  })
  const [includeDemo, setDemo] = useState<boolean>(() => readStored(K_DEMO) !== 'false')

  const setConfidence = useCallback((v: number | null) => {
    setConf(v)
    writeStored(K_CONF, v === null ? null : String(v))
  }, [])
  const setIncludeDemo = useCallback((v: boolean) => {
    setDemo(v)
    writeStored(K_DEMO, String(v))
  }, [])

  const value = useMemo(
    () => ({ confidence, includeDemo, setConfidence, setIncludeDemo }),
    [confidence, includeDemo, setConfidence, setIncludeDemo],
  )
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}

export function useSettings(): SettingsState {
  const v = useContext(Ctx)
  if (!v) throw new Error('useSettings outside SettingsProvider')
  return v
}
