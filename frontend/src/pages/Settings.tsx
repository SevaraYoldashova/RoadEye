import { Link } from 'react-router-dom'
import { LogOut } from 'lucide-react'
import { Card, ErrorCard, PageHeader, Skeleton, Switch } from '../components/ui'
import { useAuth } from '../lib/auth'
import { useHealth, useMeta } from '../lib/queries'
import { useSettings } from '../lib/settings'
import { formatBytes, formatDateTime, formatPercent } from '../lib/format'
import { useTitle } from '../hooks/useTitle'

function Row({ k, children }: { k: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-3 gap-3 py-2.5 text-sm">
      <dt className="text-ink-500">{k}</dt>
      <dd className="col-span-2 min-w-0 break-words">{children}</dd>
    </div>
  )
}
function Dot({ ok }: { ok: boolean }) {
  return <span className={`mr-2 inline-block h-2 w-2 rounded-full ${ok ? 'bg-green-600' : 'bg-red-600'}`} aria-hidden />
}

export default function Settings() {
  useTitle('Settings')
  const { user, logout } = useAuth()
  const { confidence, setConfidence, includeDemo, setIncludeDemo } = useSettings()
  const meta = useMeta()
  const health = useHealth()
  const lim = meta.data?.limits
  const conf = confidence ?? lim?.default_confidence ?? 0.25
  const h = health.data

  return (
    <>
      <PageHeader title="Settings" description="Preferences are stored in this browser only." />
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Detection defaults">
          <div>
            <div className="flex items-baseline justify-between">
              <label htmlFor="s-conf" className="label !mb-0">Default confidence threshold</label>
              <span className="num text-sm font-semibold">{formatPercent(conf)}</span>
            </div>
            <input id="s-conf" type="range" className="mt-2 w-full accent-brand" min={lim?.min_confidence ?? 0.05} max={lim?.max_confidence ?? 0.95} step={0.01} value={conf} onChange={(e) => setConfidence(Number(e.target.value))} />
            <div className="mt-2 flex items-center justify-between text-xs text-ink-500">
              <span>Used on the AI Detection page.</span>
              {confidence !== null && <button type="button" className="font-medium text-brand-hover underline" onClick={() => setConfidence(null)}>Reset to server default</button>}
            </div>
          </div>
          <div className="mt-5 border-t border-line pt-4">
            <Switch checked={includeDemo} onChange={setIncludeDemo} label="Include demo data by default" description="Applies to Overview, Reports, Map and Analytics." />
          </div>
        </Card>

        <Card title="Account">
          {user ? (
            <>
              <dl className="divide-y divide-line">
                <Row k="Name">{user.display_name}</Row>
                <Row k="Email">{user.email}</Row>
                <Row k="Role"><span className="capitalize">{user.role}</span></Row>
              </dl>
              <button type="button" className="btn-secondary mt-4" onClick={logout}><LogOut className="h-4 w-4" aria-hidden /> Sign out</button>
            </>
          ) : (
            <div className="text-sm text-ink-500">
              <p>You are not signed in. Browsing is open; saving reports and running analyses needs an account.</p>
              <Link to="/login" state={{ from: '/settings' }} className="btn-primary mt-3">Sign in</Link>
            </div>
          )}
        </Card>

        <Card title="Service status" subtitle="Live from /health">
          {health.isError ? (
            <ErrorCard error={health.error} onRetry={() => health.refetch()} title="Backend unreachable" compact />
          ) : !h ? (
            <Skeleton className="h-24" />
          ) : (
            <dl className="divide-y divide-line">
              <Row k="Overall"><Dot ok={h.status === 'ok'} />{h.status === 'ok' ? 'Operational' : 'Degraded'}</Row>
              <Row k="Database"><Dot ok={h.services.database.status === 'ok'} />{h.services.database.status}</Row>
              <Row k="AI service"><Dot ok={h.services.ai.status === 'ok'} />{h.services.ai.status} ({h.services.ai.mode} mode)</Row>
              {h.services.ai.model_name && <Row k="Model">{h.services.ai.model_name}{h.services.ai.model_version ? ` ${h.services.ai.model_version}` : ''}</Row>}
              {h.services.ai.message && <Row k="AI message">{h.services.ai.message}</Row>}
              <Row k="Version"><span className="num">{h.version}</span></Row>
              <Row k="Server time"><span className="num">{formatDateTime(h.time)}</span></Row>
            </dl>
          )}
        </Card>

        <Card title="Server limits" subtitle="From /meta">
          {meta.isError ? (
            <ErrorCard error={meta.error} onRetry={() => meta.refetch()} title="Could not load limits" compact />
          ) : !lim ? (
            <Skeleton className="h-24" />
          ) : (
            <dl className="divide-y divide-line">
              <Row k="Max upload"><span className="num">{formatBytes(lim.max_upload_bytes)}</span></Row>
              <Row k="Image types">{lim.accepted_mime_types.map((m) => m.replace('image/', '').toUpperCase()).join(', ')}</Row>
              <Row k="Confidence range"><span className="num">{formatPercent(lim.min_confidence)} to {formatPercent(lim.max_confidence)}</span> (default {formatPercent(lim.default_confidence)})</Row>
              <Row k="API version"><span className="num">{meta.data?.version}</span></Row>
            </dl>
          )}
        </Card>
      </div>
    </>
  )
}
