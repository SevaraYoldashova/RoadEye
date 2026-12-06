import { useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { FlaskConical, Loader2, LogIn } from 'lucide-react'
import { Logo } from '../components/Logo'
import { useAuth } from '../lib/auth'
import { useMeta } from '../lib/queries'
import { ApiError } from '../lib/api'
import { useTitle } from '../hooks/useTitle'

function safeFrom(state: unknown): string {
  if (typeof state === 'object' && state !== null && 'from' in state) {
    const from = (state as { from: unknown }).from
    if (typeof from === 'string' && from.startsWith('/') && !from.startsWith('//') && !from.startsWith('/login')) return from
  }
  return '/'
}

export default function Login() {
  useTitle('Sign in')
  const { user, login, sessionExpired } = useAuth()
  const meta = useMeta()
  const navigate = useNavigate()
  const loc = useLocation()
  const from = safeFrom(loc.state)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (user && !busy) return <Navigate to={from} replace />

  const creds = meta.data?.demo.demo_credentials ?? null

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setError(null)
    if (!email.trim() || !password) {
      setError('Enter your email and password.')
      return
    }
    setBusy(true)
    try {
      await login(email.trim(), password)
      navigate(from, { replace: true })
    } catch (err) {
      setBusy(false)
      if (err instanceof ApiError && err.status === 401) setError('Incorrect email or password.')
      else setError(err instanceof Error ? err.message : 'Sign in failed.')
    }
  }

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-canvas px-4 py-10">
      <Link to="/" className="mb-8 rounded focus-ring" aria-label="RoadEye home">
        <Logo />
      </Link>
      <main className="card w-full max-w-sm p-6 sm:p-7">
        <h1 className="text-lg font-semibold">Sign in</h1>
        <p className="mt-1 text-sm text-ink-500">Sign in to run AI analysis, file reports and review records.</p>
        {(from !== '/' || sessionExpired) && (
          <p className="mt-3 rounded-lg bg-brand-tint px-3 py-2 text-xs text-brand-hover">
            {sessionExpired ? 'Your session expired. ' : ''}You will return to where you were after signing in.
          </p>
        )}
        <form onSubmit={submit} className="mt-5 space-y-4" noValidate>
          <div>
            <label htmlFor="email" className="label">Email</label>
            <input id="email" type="email" autoComplete="username" className="input" value={email} onChange={(e) => setEmail(e.target.value)} />
          </div>
          <div>
            <label htmlFor="password" className="label">Password</label>
            <input id="password" type="password" autoComplete="current-password" className="input" value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
          <div aria-live="polite">
            {error && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{error}</p>}
          </div>
          <button type="submit" className="btn-primary w-full" disabled={busy}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <LogIn className="h-4 w-4" aria-hidden />}
            {busy ? 'Signing in...' : 'Sign in'}
          </button>
        </form>
        {creds && (
          <div className="mt-5 rounded-lg border border-amber-200 bg-amber-50 p-3">
            <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
              <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Demonstration environment
            </p>
            <p className="mt-1 text-xs text-amber-900">This server provides sample credentials. They only fill the form; nothing is submitted.</p>
            <button
              type="button"
              className="btn-secondary mt-2 h-8 w-full"
              onClick={() => {
                setEmail(creds.email)
                setPassword(creds.password)
                setError(null)
              }}
            >
              Use demo credentials
            </button>
          </div>
        )}
        <p className="mt-5 text-center text-xs text-ink-500">
          <Link to="/" className="underline hover:text-ink">Continue without signing in</Link> (read-only)
        </p>
      </main>
    </div>
  )
}
