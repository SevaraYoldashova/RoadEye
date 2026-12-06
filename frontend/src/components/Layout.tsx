import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import {
  AlertTriangle,
  BarChart3,
  Bell,
  CheckCircle2,
  ChevronDown,
  FileText,
  FlaskConical,
  LayoutDashboard,
  LogIn,
  LogOut,
  Map as MapIcon,
  Menu,
  ScanSearch,
  Search,
  Settings as SettingsIcon,
  ServerCrash,
  X,
} from 'lucide-react'
import { Logo } from './Logo'
import { ErrorBoundary } from './ErrorBoundary'
import { useAuth } from '../lib/auth'
import { useSettings } from '../lib/settings'
import { api } from '../lib/api'
import { useHealth } from '../lib/queries'
import { useDismiss } from '../hooks/useDismiss'
import type { HealthResponse } from '../lib/types'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/detect', label: 'AI Detection', icon: ScanSearch, end: false },
  { to: '/map', label: 'Road Map', icon: MapIcon, end: false },
  { to: '/reports', label: 'Reports', icon: FileText, end: false },
  { to: '/analytics', label: 'Analytics', icon: BarChart3, end: false },
  { to: '/settings', label: 'Settings', icon: SettingsIcon, end: false },
]

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav aria-label="Primary" className="flex flex-col gap-0.5 px-3">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors focus-ring ${
              isActive ? 'bg-brand-tint text-brand-hover' : 'text-ink-500 hover:bg-canvas hover:text-ink'
            }`
          }
        >
          <Icon className="h-[18px] w-[18px]" aria-hidden />
          {label}
        </NavLink>
      ))}
    </nav>
  )
}

interface Notice {
  id: string
  tone: 'warn' | 'error' | 'info'
  title: string
  body: string
  to?: string
}

function buildNotices(health: HealthResponse | undefined, healthFailed: boolean, unverified: number | undefined): Notice[] {
  const out: Notice[] = []
  if (healthFailed) {
    out.push({ id: 'backend', tone: 'error', title: 'Backend unreachable', body: 'The RoadEye API did not respond to the health check.' })
  } else if (health) {
    if (health.services.database.status !== 'ok')
      out.push({ id: 'db', tone: 'error', title: 'Database unavailable', body: 'Reports cannot be loaded or saved until the database recovers.' })
    const ai = health.services.ai
    if (ai.mode === 'demo')
      out.push({ id: 'ai-demo', tone: 'warn', title: 'AI is in demo mode', body: 'Detections are sample output, not real model inference.', to: '/settings' })
    else if (ai.status === 'unavailable' || ai.mode === 'unavailable')
      out.push({ id: 'ai-down', tone: 'error', title: 'AI service unavailable', body: 'New images cannot be analysed right now.', to: '/settings' })
  }
  if (unverified && unverified > 0)
    out.push({
      id: 'unverified',
      tone: 'info',
      title: `${unverified} report${unverified === 1 ? '' : 's'} awaiting review`,
      body: 'Unverified reports need a human decision.',
      to: '/reports?status=unverified',
    })
  return out
}

function NotificationBell() {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  useDismiss(ref, open, () => setOpen(false))
  const { includeDemo } = useSettings()
  const health = useHealth()
  const unv = useQuery({
    queryKey: ['reports', 'unverified-count', includeDemo],
    queryFn: ({ signal }) => api.reports({ status: 'unverified', page_size: 1, include_demo: includeDemo }, signal),
    refetchInterval: 60_000,
  })
  const notices = useMemo(
    () => buildNotices(health.data, health.isError, unv.data?.total),
    [health.data, health.isError, unv.data?.total],
  )
  const count = notices.length
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="relative flex h-9 w-9 items-center justify-center rounded-lg text-ink-500 hover:bg-canvas hover:text-ink focus-ring"
        aria-label={count ? `Notifications, ${count} item${count === 1 ? '' : 's'}` : 'Notifications, none'}
        aria-expanded={open}
        aria-haspopup="true"
      >
        <Bell className="h-[18px] w-[18px]" aria-hidden />
        {count > 0 && (
          <span className="num absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-brand px-1 text-[10px] font-semibold text-white">
            {count}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 top-11 z-50 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-xl border border-line bg-white shadow-pop">
          <div className="border-b border-line px-4 py-2.5 text-xs font-semibold uppercase tracking-wider text-ink-500">
            Notifications
          </div>
          {count === 0 ? (
            <div className="flex flex-col items-center px-4 py-8 text-center">
              <CheckCircle2 className="mb-2 h-6 w-6 text-ink-300" aria-hidden />
              <p className="text-sm font-medium">Nothing needs attention</p>
              <p className="mt-0.5 text-xs text-ink-500">Services are healthy and no reports await review.</p>
            </div>
          ) : (
            <ul className="max-h-80 divide-y divide-line overflow-y-auto">
              {notices.map((n) => {
                const Icon = n.tone === 'error' ? ServerCrash : n.tone === 'warn' ? FlaskConical : FileText
                const color = n.tone === 'error' ? 'text-red-600' : n.tone === 'warn' ? 'text-amber-600' : 'text-brand'
                const inner = (
                  <div className="flex gap-3 px-4 py-3">
                    <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${color}`} aria-hidden />
                    <div>
                      <p className="text-sm font-medium text-ink">{n.title}</p>
                      <p className="mt-0.5 text-xs text-ink-500">{n.body}</p>
                    </div>
                  </div>
                )
                return (
                  <li key={n.id}>
                    {n.to ? (
                      <Link to={n.to} onClick={() => setOpen(false)} className="block hover:bg-canvas focus-ring">
                        {inner}
                      </Link>
                    ) : (
                      inner
                    )}
                  </li>
                )
              })}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}

function ProfileMenu() {
  const { user, logout } = useAuth()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)
  const navigate = useNavigate()
  const loc = useLocation()
  useDismiss(ref, open, () => setOpen(false))
  if (!user) {
    return (
      <Link to="/login" state={{ from: loc.pathname + loc.search }} className="btn-primary h-9">
        <LogIn className="h-4 w-4" aria-hidden /> Sign in
      </Link>
    )
  }
  const initials = user.display_name
    .split(/\s+/)
    .map((p) => p[0])
    .slice(0, 2)
    .join('')
    .toUpperCase()
  return (
    <div className="relative" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex items-center gap-2 rounded-lg py-1 pl-1 pr-2 hover:bg-canvas focus-ring"
        aria-expanded={open}
        aria-haspopup="true"
        aria-label={`Account menu for ${user.display_name}`}
      >
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-ink text-xs font-semibold text-white">{initials}</span>
        <span className="hidden text-left leading-tight sm:block">
          <span className="block max-w-[10rem] truncate text-sm font-medium">{user.display_name}</span>
          <span className="block text-2xs capitalize text-ink-500">{user.role}</span>
        </span>
        <ChevronDown className="hidden h-4 w-4 text-ink-400 sm:block" aria-hidden />
      </button>
      {open && (
        <div className="absolute right-0 top-12 z-50 w-60 overflow-hidden rounded-xl border border-line bg-white shadow-pop">
          <div className="border-b border-line px-4 py-3">
            <p className="truncate text-sm font-semibold">{user.display_name}</p>
            <p className="truncate text-xs text-ink-500">{user.email}</p>
            <p className="mt-1.5 inline-block rounded bg-brand-tint px-1.5 py-0.5 text-2xs font-semibold capitalize text-brand-hover">
              {user.role}
            </p>
          </div>
          <Link to="/settings" onClick={() => setOpen(false)} className="flex items-center gap-2 px-4 py-2.5 text-sm hover:bg-canvas">
            <SettingsIcon className="h-4 w-4 text-ink-400" aria-hidden /> Settings
          </Link>
          <button
            type="button"
            onClick={() => {
              setOpen(false)
              logout()
              navigate('/')
            }}
            className="flex w-full items-center gap-2 px-4 py-2.5 text-sm hover:bg-canvas"
          >
            <LogOut className="h-4 w-4 text-ink-400" aria-hidden /> Sign out
          </button>
        </div>
      )}
    </div>
  )
}

function GlobalSearch() {
  const navigate = useNavigate()
  const [q, setQ] = useState('')
  const submit = (e: FormEvent) => {
    e.preventDefault()
    const t = q.trim()
    navigate(t ? `/reports?search=${encodeURIComponent(t)}` : '/reports')
  }
  return (
    <form role="search" onSubmit={submit} className="relative w-full max-w-md">
      <label htmlFor="global-search" className="sr-only">
        Search reports
      </label>
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" aria-hidden />
      <input
        id="global-search"
        value={q}
        onChange={(e) => setQ(e.target.value)}
        placeholder="Search reports by ID, location or type"
        className="input bg-canvas pl-9"
        autoComplete="off"
      />
    </form>
  )
}

function ServiceBanner() {
  const { data, isError } = useHealth()
  if (isError) {
    return (
      <div role="status" className="flex items-center gap-2 border-b border-red-200 bg-red-50 px-4 py-1.5 text-xs text-red-900">
        <ServerCrash className="h-3.5 w-3.5 shrink-0" aria-hidden />
        <span>Cannot reach the RoadEye API. Data shown may be unavailable.</span>
      </div>
    )
  }
  if (!data) return null
  const ai = data.services.ai
  if (ai.mode === 'demo') {
    return (
      <div role="status" className="flex items-center gap-2 border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-xs text-amber-900">
        <FlaskConical className="h-3.5 w-3.5 shrink-0" aria-hidden />
        <span>
          <strong className="font-semibold">Demo mode:</strong> AI detections are sample output, not real model inference.
        </span>
      </div>
    )
  }
  if (ai.status === 'unavailable' || ai.mode === 'unavailable') {
    return (
      <div role="status" className="flex items-center gap-2 border-b border-red-200 bg-red-50 px-4 py-1.5 text-xs text-red-900">
        <AlertTriangle className="h-3.5 w-3.5 shrink-0" aria-hidden />
        <span>
          <strong className="font-semibold">AI service unavailable:</strong> new images cannot be analysed right now. Existing reports remain available.
        </span>
      </div>
    )
  }
  return null
}

export default function Layout() {
  const [drawer, setDrawer] = useState(false)
  const loc = useLocation()
  const { sessionExpired, clearSessionExpired } = useAuth()
  const drawerRef = useRef<HTMLDivElement>(null)

  useEffect(() => setDrawer(false), [loc.pathname])
  useEffect(() => {
    if (!drawer) return
    const onKey = (e: KeyboardEvent) => e.key === 'Escape' && setDrawer(false)
    document.addEventListener('keydown', onKey)
    drawerRef.current?.querySelector<HTMLElement>('a')?.focus()
    return () => document.removeEventListener('keydown', onKey)
  }, [drawer])

  const isMap = loc.pathname === '/map'

  return (
    <div className="flex min-h-screen">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-[3000] focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:shadow-pop">
        Skip to content
      </a>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-line bg-white lg:flex">
        <div className="flex h-16 items-center px-6">
          <Link to="/" aria-label="RoadEye home" className="focus-ring rounded">
            <Logo />
          </Link>
        </div>
        <div className="flex-1 overflow-y-auto py-2">
          <NavList />
        </div>
        <div className="border-t border-line px-6 py-4 text-2xs leading-relaxed text-ink-400">
          AI observations are preliminary and require human verification.
        </div>
      </aside>

      {drawer && (
        <div className="fixed inset-0 z-[1200] lg:hidden">
          <div className="absolute inset-0 bg-ink/40" onClick={() => setDrawer(false)} aria-hidden />
          <div
            ref={drawerRef}
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
            className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-white shadow-pop"
          >
            <div className="flex h-16 items-center justify-between px-5">
              <Logo />
              <button type="button" onClick={() => setDrawer(false)} className="rounded p-1.5 text-ink-500 hover:text-ink focus-ring" aria-label="Close menu">
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="flex-1 overflow-y-auto py-2">
              <NavList onNavigate={() => setDrawer(false)} />
            </div>
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col lg:pl-60">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-white/95 px-4 backdrop-blur sm:px-6">
          <button
            type="button"
            onClick={() => setDrawer(true)}
            className="flex h-9 w-9 items-center justify-center rounded-lg text-ink-500 hover:bg-canvas hover:text-ink focus-ring lg:hidden"
            aria-label="Open navigation menu"
            aria-expanded={drawer}
          >
            <Menu className="h-5 w-5" />
          </button>
          <Link to="/" className="focus-ring rounded lg:hidden" aria-label="RoadEye home">
            <span className="hidden sm:block"><Logo /></span>
            <span className="sm:hidden"><Logo /></span>
          </Link>
          <div className="ml-auto flex flex-1 items-center justify-end gap-2 sm:gap-3">
            <div className="hidden flex-1 justify-center md:flex"><GlobalSearch /></div>
            <NotificationBell />
            <ProfileMenu />
          </div>
        </header>
        <ServiceBanner />
        {sessionExpired && (
          <div role="alert" className="flex items-center justify-between gap-3 border-b border-amber-200 bg-amber-50 px-4 py-1.5 text-xs text-amber-900">
            <span>Your session expired. Sign in again to continue.</span>
            <span className="flex items-center gap-3">
              <Link to="/login" state={{ from: loc.pathname + loc.search }} className="font-semibold underline">Sign in</Link>
              <button type="button" onClick={clearSessionExpired} className="focus-ring rounded" aria-label="Dismiss">
                <X className="h-3.5 w-3.5" />
              </button>
            </span>
          </div>
        )}
        <div className="border-b border-line bg-white px-4 py-2 md:hidden">
          <GlobalSearch />
        </div>
        <main id="main" tabIndex={-1} className={isMap ? 'flex min-h-0 flex-1 flex-col' : 'mx-auto w-full max-w-[1320px] flex-1 px-4 py-6 sm:px-6 lg:px-8'}>
          <ErrorBoundary resetKey={loc.pathname}>
            <Outlet />
          </ErrorBoundary>
        </main>
      </div>
    </div>
  )
}
