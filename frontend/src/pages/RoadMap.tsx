import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { MapContainer, Marker, Popup, useMap } from 'react-leaflet'
import L from 'leaflet'
import { Crosshair, FlaskConical, MapPinOff, X } from 'lucide-react'
import { Tiles } from '../components/maps'
import { CategoryChip, ErrorCard, StatusBadge, Switch, DemoBadge } from '../components/ui'
import { categoryIcon } from '../lib/leaflet'
import { CATEGORY_LABEL, CATEGORY_ORDER, STATUS_LABEL, STATUS_ORDER, categoryColor } from '../lib/categories'
import { formatCoord, formatDateTime, formatPercent } from '../lib/format'
import { useMeta, useReports } from '../lib/queries'
import { useSettings } from '../lib/settings'
import type { DamageCategory, Report, VerificationStatus } from '../lib/types'
import { useTitle } from '../hooks/useTitle'

function Fit({ reports, nonce }: { reports: Report[]; nonce: number }) {
  const map = useMap()
  useEffect(() => {
    if (reports.length === 0) return
    const pts = reports.map((r) => [r.latitude, r.longitude] as [number, number])
    if (pts.length === 1) map.setView(pts[0], 14)
    else map.fitBounds(L.latLngBounds(pts), { padding: [40, 40], maxZoom: 15 })
    // fit on first load and on explicit request only, not on every filter tick
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [nonce, reports.length > 0])
  return null
}

function Resize({ dep }: { dep: unknown }) {
  const map = useMap()
  useEffect(() => {
    const t = window.setTimeout(() => map.invalidateSize(), 50)
    return () => window.clearTimeout(t)
  }, [dep, map])
  return null
}

function DetailPanel({ r, onClose }: { r: Report; onClose: () => void }) {
  return (
    <aside aria-label="Selected report" className="absolute inset-x-0 bottom-0 z-[1000] max-h-[60%] overflow-y-auto border-t border-line bg-white p-4 shadow-pop md:inset-y-0 md:left-auto md:right-0 md:max-h-none md:w-80 md:border-l md:border-t-0">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="num text-base font-semibold">{r.code}</p>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <CategoryChip category={r.damage_category} label={r.category_label} size="sm" />
            {r.is_demo && <DemoBadge />}
          </div>
        </div>
        <button type="button" onClick={onClose} className="rounded p-1 text-ink-500 hover:text-ink focus-ring" aria-label="Close details"><X className="h-4 w-4" /></button>
      </div>
      {r.is_demo && (
        <p className="mt-3 flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900">
          <FlaskConical className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden /> Demonstration location: sample data, not a real road observation.
        </p>
      )}
      {r.image_url && <img src={r.annotated_image_url ?? r.image_url} alt={`Image for ${r.code}`} className="mt-3 max-h-40 w-full rounded-lg object-cover" />}
      <dl className="mt-3 space-y-2 text-sm">
        <div><dt className="text-xs text-ink-500">Status</dt><dd><StatusBadge status={r.verification_status} /></dd></div>
        <div><dt className="text-xs text-ink-500">Location</dt><dd>{r.location_description || 'No description'}</dd></div>
        <div><dt className="text-xs text-ink-500">Coordinates</dt><dd className="num">{formatCoord(r.latitude)}, {formatCoord(r.longitude)}</dd></div>
        <div><dt className="text-xs text-ink-500">Confidence</dt><dd className="num">{r.confidence === null ? 'n/a (manual report)' : formatPercent(r.confidence)}</dd></div>
        <div><dt className="text-xs text-ink-500">Reported</dt><dd className="num">{formatDateTime(r.created_at)}</dd></div>
      </dl>
      <Link to={`/reports/${r.id}`} className="btn-primary mt-4 w-full">View details</Link>
    </aside>
  )
}

export default function RoadMap() {
  useTitle('Road Map')
  const meta = useMeta()
  const { includeDemo, setIncludeDemo } = useSettings()
  const [category, setCategory] = useState('')
  const [status, setStatus] = useState('')
  const [selected, setSelected] = useState<number | null>(null)
  const [fitNonce, setFitNonce] = useState(0)
  // Fetch unfiltered by category/status so legend counts stay meaningful; filter client-side.
  const q = useReports({ include_demo: includeDemo, page_size: 500 })
  const all = useMemo(() => q.data?.items ?? [], [q.data])

  const counts = useMemo(() => {
    const c: Record<string, number> = {}
    for (const r of all) c[r.damage_category] = (c[r.damage_category] ?? 0) + 1
    return c
  }, [all])
  const statusCounts = useMemo(() => {
    const c: Record<string, number> = {}
    for (const r of all) c[r.verification_status] = (c[r.verification_status] ?? 0) + 1
    return c
  }, [all])
  const shown = useMemo(
    () => all.filter((r) => (!category || r.damage_category === category) && (!status || r.verification_status === status)),
    [all, category, status],
  )
  const sel = shown.find((r) => r.id === selected) ?? null
  const center = meta.data?.map.default_center ?? { lat: 37.95, lng: 58.38 }
  const zoom = meta.data?.map.default_zoom ?? 12
  const truncated = q.data ? q.data.total > q.data.items.length : false

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="flex flex-wrap items-end gap-3 border-b border-line bg-white px-4 py-3 sm:px-6">
        <h1 className="mr-2 self-center text-lg font-semibold">Road Map</h1>
        <div>
          <label htmlFor="mf-cat" className="label">Category</label>
          <select id="mf-cat" className="input pr-8" value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">All categories ({all.length})</option>
            {CATEGORY_ORDER.map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]} ({counts[c] ?? 0})</option>)}
          </select>
        </div>
        <div>
          <label htmlFor="mf-st" className="label">Status</label>
          <select id="mf-st" className="input pr-8" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {STATUS_ORDER.map((s: VerificationStatus) => <option key={s} value={s}>{STATUS_LABEL[s]} ({statusCounts[s] ?? 0})</option>)}
          </select>
        </div>
        <div className="pb-1.5"><Switch checked={includeDemo} onChange={setIncludeDemo} label="Include demo data" /></div>
        <button type="button" className="btn-secondary ml-auto" onClick={() => setFitNonce((n) => n + 1)} disabled={shown.length === 0}>
          <Crosshair className="h-4 w-4" aria-hidden /> Fit to reports
        </button>
      </div>
      {q.isError && <div className="p-4"><ErrorCard error={q.error} onRetry={() => q.refetch()} title="Could not load reports" /></div>}
      <div className="relative min-h-[420px] flex-1">
        <MapContainer center={[center.lat, center.lng]} zoom={zoom} className="absolute inset-0" scrollWheelZoom>
          <Tiles />
          <Resize dep={sel?.id ?? null} />
          <Fit reports={shown} nonce={fitNonce} />
          {shown.map((r) => (
            <Marker
              key={r.id}
              position={[r.latitude, r.longitude]}
              icon={categoryIcon(r.damage_category as DamageCategory, r.is_demo, r.id === selected)}
              eventHandlers={{ click: () => setSelected(r.id) }}
              title={`${r.code} ${r.category_label}`}
            >
              <Popup>
                <strong>{r.code}</strong> {r.is_demo && <span className="font-semibold text-amber-800">(DEMO)</span>}
                <br />
                {r.category_label}
                <br />
                <span className="text-ink-500">{r.location_description || 'No description'}</span>
                <br />
                <Link to={`/reports/${r.id}`} className="font-semibold text-brand-hover underline">View details</Link>
              </Popup>
            </Marker>
          ))}
        </MapContainer>
        <div className="pointer-events-none absolute bottom-7 left-3 z-[900] max-w-[220px] rounded-lg border border-line bg-white/95 p-3 text-xs shadow-card">
          <p className="mb-1.5 font-semibold">Legend</p>
          <ul className="space-y-1">
            {CATEGORY_ORDER.map((c) => (
              <li key={c} className="flex items-center gap-2">
                <span className="h-2.5 w-2.5 rounded-full" style={{ backgroundColor: categoryColor(c) }} aria-hidden />
                {CATEGORY_LABEL[c]} <span className="num ml-auto text-ink-500">{counts[c] ?? 0}</span>
              </li>
            ))}
          </ul>
          <p className="mt-2 flex items-center gap-1.5 text-ink-500"><span className="inline-block h-3 w-3 rounded-full border-2 border-dashed border-amber-800" aria-hidden /> Dashed ring = demo record</p>
        </div>
        {q.data && shown.length === 0 && (
          <div className="pointer-events-none absolute inset-x-0 top-20 z-[900] mx-auto w-72 rounded-xl border border-line bg-white p-5 text-center shadow-card">
            <MapPinOff className="mx-auto mb-2 h-6 w-6 text-ink-400" aria-hidden />
            <p className="text-sm font-semibold">No reports to show</p>
            <p className="mt-1 text-xs text-ink-500">{all.length ? 'No reports match these filters.' : 'Save an AI analysis or add a manual report and it will appear here.'}</p>
          </div>
        )}
        {truncated && <p className="absolute right-3 top-3 z-[900] rounded bg-white/95 px-2 py-1 text-xs text-ink-500 shadow-card">Showing the newest {all.length} of {q.data?.total} reports.</p>}
        {sel && <DetailPanel r={sel} onClose={() => setSelected(null)} />}
      </div>
    </div>
  )
}
