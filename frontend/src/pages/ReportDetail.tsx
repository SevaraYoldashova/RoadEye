import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ArrowLeft, FileX, FlaskConical, Info, Loader2, Trash2 } from 'lucide-react'
import { Card, CategoryChip, ConfidenceBar, DemoBadge, ErrorCard, Modal, Skeleton, StatusBadge } from '../components/ui'
import BboxImage from '../components/BboxImage'
import { MiniMap } from '../components/maps'
import { api, ApiError } from '../lib/api'
import { qk } from '../lib/queries'
import { useAuth } from '../lib/auth'
import { useToast } from '../components/Toast'
import { SOURCE_LABEL, STATUS_LABEL, STATUS_ORDER, categoryColor } from '../lib/categories'
import { formatCoord, formatDateTime, formatPercent } from '../lib/format'
import type { ReportDetail, VerificationStatus } from '../lib/types'
import { useTitle } from '../hooks/useTitle'

function Meta({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="grid grid-cols-3 gap-3 py-2.5 text-sm">
      <dt className="text-ink-500">{label}</dt>
      <dd className="col-span-2 min-w-0 break-words">{children}</dd>
    </div>
  )
}

function StatusPanel({ report }: { report: ReportDetail }) {
  const { user } = useAuth()
  const qc = useQueryClient()
  const toast = useToast()
  const [status, setStatus] = useState<VerificationStatus>(report.verification_status)
  const [note, setNote] = useState('')
  const allowed = user?.role === 'reviewer' || user?.role === 'admin'
  const m = useMutation({
    mutationFn: () => api.updateStatus(report.id, status, note.trim()),
    onSuccess: (r) => {
      qc.setQueryData(qk.report(String(report.id)), r)
      void qc.invalidateQueries({ queryKey: ['reports'] })
      void qc.invalidateQueries({ queryKey: ['stats'] })
      void qc.invalidateQueries({ queryKey: ['analytics'] })
      setNote('')
      toast.success(`Status set to ${STATUS_LABEL[r.verification_status]}.`)
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : 'Could not update status.'),
  })
  const reason = !user
    ? 'Sign in with a reviewer or admin account to change verification status.'
    : !allowed
      ? `Only reviewers and administrators can change verification status. You are signed in as ${user.role}.`
      : null
  return (
    <Card title="Verification" subtitle="A person must confirm AI observations.">
      <div className="mb-3"><StatusBadge status={report.verification_status} /></div>
      <form
        onSubmit={(e: FormEvent) => {
          e.preventDefault()
          m.mutate()
        }}
        className="space-y-3"
      >
        <div>
          <label htmlFor="st" className="label">Set status</label>
          <select id="st" className="input" value={status} disabled={!allowed} onChange={(e) => setStatus(e.target.value as VerificationStatus)} aria-describedby={reason ? 'st-why' : undefined}>
            {STATUS_ORDER.map((s) => (
              <option key={s} value={s}>{STATUS_LABEL[s]}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="st-note" className="label">Note (optional)</label>
          <textarea id="st-note" className="input" rows={2} value={note} disabled={!allowed} onChange={(e) => setNote(e.target.value)} maxLength={2000} />
        </div>
        <button type="submit" className="btn-primary w-full" disabled={!allowed || m.isPending || status === report.verification_status}>
          {m.isPending && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />} Update status
        </button>
        {reason && (
          <p id="st-why" className="flex items-start gap-2 text-xs text-ink-500">
            <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
            {reason}
            {!user && <Link to="/login" state={{ from: `/reports/${report.id}` }} className="ml-1 font-medium text-brand-hover underline">Sign in</Link>}
          </p>
        )}
      </form>
    </Card>
  )
}

function NotesPanel({ report }: { report: ReportDetail }) {
  const { user } = useAuth()
  const loc = useLocation()
  const qc = useQueryClient()
  const toast = useToast()
  const [body, setBody] = useState('')
  const m = useMutation({
    mutationFn: () => api.addNote(report.id, body.trim()),
    onSuccess: () => {
      setBody('')
      void qc.invalidateQueries({ queryKey: qk.report(String(report.id)) })
      toast.success('Note added.')
    },
    onError: (e) => toast.error(e instanceof Error ? e.message : 'Could not add the note.'),
  })
  return (
    <Card title={`Notes (${report.notes.length})`}>
      {report.notes.length === 0 ? (
        <p className="mb-4 text-sm text-ink-500">No notes yet.</p>
      ) : (
        <ul className="mb-4 space-y-3">
          {report.notes.map((n) => (
            <li key={n.id} className="rounded-lg bg-canvas px-3 py-2.5">
              <p className="whitespace-pre-wrap break-words text-sm">{n.body}</p>
              <p className="mt-1 text-2xs text-ink-500">{n.author?.display_name ?? 'System'} · {formatDateTime(n.created_at)}</p>
            </li>
          ))}
        </ul>
      )}
      {user ? (
        <form
          onSubmit={(e: FormEvent) => {
            e.preventDefault()
            if (body.trim()) m.mutate()
          }}
        >
          <label htmlFor="note" className="label">Add a note</label>
          <textarea id="note" className="input" rows={3} maxLength={2000} value={body} onChange={(e) => setBody(e.target.value)} />
          <div className="mt-2 flex justify-end">
            <button type="submit" className="btn-secondary" disabled={!body.trim() || m.isPending}>
              {m.isPending && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />} Add note
            </button>
          </div>
        </form>
      ) : (
        <p className="text-sm text-ink-500">
          <Link to="/login" state={{ from: loc.pathname }} className="font-medium text-brand-hover underline">Sign in</Link> to add a note.
        </p>
      )}
    </Card>
  )
}

function DeleteButton({ report }: { report: ReportDetail }) {
  const { user } = useAuth()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const [open, setOpen] = useState(false)
  const can = !!user && (user.role === 'admin' || report.created_by?.id === user.id)
  const m = useMutation({
    mutationFn: () => api.deleteReport(report.id),
    onSuccess: () => {
      qc.removeQueries({ queryKey: qk.report(String(report.id)) })
      void qc.invalidateQueries({ queryKey: ['reports'] })
      void qc.invalidateQueries({ queryKey: ['stats'] })
      void qc.invalidateQueries({ queryKey: ['analytics'] })
      toast.success(`Report ${report.code} deleted.`)
      navigate('/reports', { replace: true })
    },
    onError: (e) => {
      setOpen(false)
      toast.error(e instanceof ApiError && e.status === 403 ? 'You are not allowed to delete this report.' : e instanceof Error ? e.message : 'Delete failed.')
    },
  })
  if (!can) return null
  return (
    <>
      <button type="button" className="btn-danger" onClick={() => setOpen(true)}>
        <Trash2 className="h-4 w-4" aria-hidden /> Delete
      </button>
      <Modal open={open} onClose={() => setOpen(false)} title={`Delete ${report.code}?`}>
        <p className="text-sm text-ink-700">This permanently removes the report, its detections and notes. This cannot be undone.</p>
        <div className="mt-5 flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
          <button type="button" className="btn bg-red-600 text-white hover:bg-red-700" disabled={m.isPending} onClick={() => m.mutate()}>
            {m.isPending && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />} Delete report
          </button>
        </div>
      </Modal>
    </>
  )
}

export default function ReportDetailPage() {
  const { id = '' } = useParams()
  const q = useQuery({ queryKey: qk.report(id), queryFn: () => api.report(id) })
  const [active, setActive] = useState<number | null>(null)
  const r = q.data
  useTitle(r ? r.code : 'Report')

  const back = (
    <Link to="/reports" className="mb-4 inline-flex items-center gap-1.5 rounded text-sm text-ink-500 hover:text-ink focus-ring">
      <ArrowLeft className="h-4 w-4" aria-hidden /> All reports
    </Link>
  )

  if (q.isLoading)
    return (
      <>
        {back}
        <div className="grid gap-5 lg:grid-cols-3" aria-busy="true" aria-label="Loading report">
          <Skeleton className="h-96 lg:col-span-2" />
          <Skeleton className="h-96" />
        </div>
      </>
    )
  if (q.isError) {
    const notFound = q.error instanceof ApiError && q.error.status === 404
    return (
      <>
        {back}
        {notFound ? (
          <div className="card">
            <div className="flex flex-col items-center px-6 py-14 text-center">
              <FileX className="mb-3 h-8 w-8 text-ink-300" aria-hidden />
              <h1 className="text-base font-semibold">Report not found</h1>
              <p className="mt-1 max-w-sm text-sm text-ink-500">Report {id} does not exist. It may have been deleted.</p>
              <Link to="/reports" className="btn-secondary mt-4">Browse reports</Link>
            </div>
          </div>
        ) : (
          <ErrorCard error={q.error} onRetry={() => q.refetch()} title="Could not load this report" />
        )}
      </>
    )
  }
  if (!r) return null

  return (
    <>
      {back}
      <div className="mb-5 flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="num text-xl font-semibold sm:text-2xl">{r.code}</h1>
            <CategoryChip category={r.damage_category} label={r.category_label} />
            <StatusBadge status={r.verification_status} />
            {r.is_demo && <DemoBadge />}
          </div>
          <p className="mt-1 text-sm text-ink-500">{r.location_description || 'No location description'} · reported {formatDateTime(r.created_at)}</p>
        </div>
        <DeleteButton report={r} />
      </div>

      {r.is_demo && (
        <div role="note" className="mb-5 flex items-start gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-900">
          <FlaskConical className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
          <p>
            <strong className="font-semibold">Demonstration record.</strong>{' '}
            {r.source === 'ai_demo'
              ? 'This report came from demo-mode sample detections, not real model inference.'
              : 'This is seeded sample data and does not describe a real road observation.'}
          </p>
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Card title="Image">
            <BboxImage originalUrl={r.image_url} annotatedUrl={r.annotated_image_url} detections={r.detections} activeIndex={active} onActive={setActive} alt={`Road image for ${r.code}`} />
          </Card>
          <Card title={`Detections (${r.detections.length})`} bodyClassName="p-0">
            {r.detections.length === 0 ? (
              <p className="p-5 text-sm text-ink-500">
                {r.source === 'manual' ? 'This is a manual report, so it has no model detections.' : 'No detections were stored for this report. The category was set by a person.'}
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[480px]">
                  <caption className="sr-only">Detections</caption>
                  <thead className="border-b border-line bg-canvas/60">
                    <tr>
                      <th scope="col" className="th">Category</th>
                      <th scope="col" className="th">Model label</th>
                      <th scope="col" className="th">Confidence</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-line">
                    {r.detections.map((d, i) => (
                      <tr key={d.id ?? i} className={active === i ? 'bg-brand-tint/60' : ''} onMouseEnter={() => setActive(i)} onMouseLeave={() => setActive(null)}>
                        <td className="td"><CategoryChip category={d.category} label={d.category_label} size="sm" /></td>
                        <td className="td text-ink-700">{d.raw_label}</td>
                        <td className="td"><ConfidenceBar value={d.confidence} color={categoryColor(d.category)} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>
          <NotesPanel report={r} />
        </div>

        <div className="space-y-5">
          <StatusPanel key={r.verification_status} report={r} />
          <Card title="Details">
            <dl className="-my-1 divide-y divide-line">
              <Meta label="Source">{SOURCE_LABEL[r.source]}</Meta>
              <Meta label="Confidence"><span className="num">{r.confidence === null ? 'n/a (manual)' : formatPercent(r.confidence, 1)}</span></Meta>
              <Meta label="Coordinates"><span className="num">{formatCoord(r.latitude)}, {formatCoord(r.longitude)}</span></Meta>
              <Meta label="Reported by">{r.created_by?.display_name ?? 'Seeded data'}</Meta>
              <Meta label="Created">{formatDateTime(r.created_at)}</Meta>
              <Meta label="Updated">{formatDateTime(r.updated_at)}</Meta>
              {r.description && <Meta label="Description"><span className="whitespace-pre-wrap">{r.description}</span></Meta>}
            </dl>
          </Card>
          <Card title="Location" bodyClassName="p-3">
            <MiniMap lat={r.latitude} lng={r.longitude} category={r.damage_category} demo={r.is_demo} />
            <p className="mt-2 px-2 text-xs text-ink-500">{r.is_demo ? 'Demonstration location' : r.location_description || 'Reported location'}</p>
          </Card>
        </div>
      </div>
    </>
  )
}
