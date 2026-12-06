import { useCallback, useEffect, useMemo, useRef, useState, type DragEvent, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { AlertTriangle, CheckCircle2, FlaskConical, ImagePlus, Info, Loader2, RotateCw, ScanSearch, UploadCloud, X } from 'lucide-react'
import { Card, CategoryChip, ConfidenceBar, ErrorCard, PageHeader } from '../components/ui'
import BboxImage from '../components/BboxImage'
import LocationField from '../components/LocationField'
import type { LatLng } from '../components/maps'
import { useToast } from '../components/Toast'
import { api, ApiError } from '../lib/api'
import { useAuth } from '../lib/auth'
import { useMeta } from '../lib/queries'
import { useSettings } from '../lib/settings'
import { CATEGORY_LABEL, CATEGORY_ORDER, categoryColor } from '../lib/categories'
import { formatBytes, formatElapsed, formatPercent } from '../lib/format'
import { analysisErrorMessage, clamp, validateImageFile } from '../lib/validation'
import type { AnalysisResult, DamageCategory } from '../lib/types'
import { useTitle } from '../hooks/useTitle'

type Phase = 'idle' | 'analysing' | 'done' | 'error'
const FALLBACK_CENTER = { lat: 37.95, lng: 58.38 }

function useElapsed(running: boolean): number {
  const [ms, setMs] = useState(0)
  useEffect(() => {
    if (!running) return
    const start = Date.now()
    setMs(0)
    const t = window.setInterval(() => setMs(Date.now() - start), 250)
    return () => window.clearInterval(t)
  }, [running])
  return ms
}

function DemoNotice({ text }: { text: string }) {
  return (
    <div role="status" className="flex items-start gap-3 rounded-xl border-2 border-amber-400 bg-amber-50 p-4 text-amber-950">
      <FlaskConical className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" aria-hidden />
      <div>
        <p className="text-sm font-bold uppercase tracking-wide">Demo mode: not real AI output</p>
        <p className="mt-0.5 text-sm">{text}</p>
      </div>
    </div>
  )
}

function SavePanel({ result }: { result: AnalysisResult }) {
  const { user } = useAuth()
  const meta = useMeta()
  const navigate = useNavigate()
  const loc = useLocation()
  const qc = useQueryClient()
  const toast = useToast()
  const hasDet = result.detections.length > 0
  const [point, setPoint] = useState<LatLng | null>(null)
  const [locDesc, setLocDesc] = useState('')
  const [desc, setDesc] = useState('')
  const [category, setCategory] = useState<DamageCategory | ''>('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!hasDet && !category) errs.damage_category = 'No damage was detected, so choose the damage type you observed.'
    if (!point) errs.latitude = 'Place the report on the map or enter coordinates.'
    setErrors(errs)
    setFormError(null)
    if (Object.keys(errs).length || !point) return
    setBusy(true)
    try {
      const r = await api.createReport({
        analysis_id: result.analysis_id,
        damage_category: category || undefined,
        latitude: point.lat,
        longitude: point.lng,
        location_description: locDesc.trim() || undefined,
        description: desc.trim() || undefined,
      })
      await Promise.all([
        qc.invalidateQueries({ queryKey: ['reports'] }),
        qc.invalidateQueries({ queryKey: ['stats'] }),
        qc.invalidateQueries({ queryKey: ['analytics'] }),
      ])
      toast.success(`Report ${r.code} saved.`)
      navigate(`/reports/${r.id}`)
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.details) {
          const d = { ...err.details }
          if (d.analysis_id) delete d.analysis_id
          setErrors(d)
        }
        setFormError(
          err.status === 409
            ? 'This analysis has already been saved as a report. Run a new analysis to save another.'
            : err.status === 404
              ? 'This analysis is no longer available on the server. Run the analysis again.'
              : err.status === 401
                ? 'Your session expired. Sign in again to save this report.'
                : err.message,
        )
      } else setFormError('Could not save the report.')
    } finally {
      setBusy(false)
    }
  }

  if (!user) {
    return (
      <Card title="Save as report">
        <p className="text-sm text-ink-500">Sign in to save this analysis as a report.</p>
        <Link to="/login" state={{ from: loc.pathname }} className="btn-primary mt-3">Sign in</Link>
      </Card>
    )
  }
  return (
    <Card title="Save as report" subtitle="Saving creates an unverified report that a reviewer must confirm.">
      <form onSubmit={submit} noValidate className="space-y-4">
        <LocationField
          idPrefix="dt"
          value={point}
          onChange={setPoint}
          center={meta.data?.map.default_center ?? FALLBACK_CENTER}
          zoom={meta.data?.map.default_zoom ?? 12}
          errors={{ latitude: errors.latitude, longitude: errors.longitude }}
        />
        <div>
          <label htmlFor="dt-ld" className="label">Location description</label>
          <input id="dt-ld" className="input" maxLength={300} value={locDesc} onChange={(e) => setLocDesc(e.target.value)} placeholder="Street, landmark or intersection" />
          {errors.location_description && <p className="mt-1 text-xs text-red-700">{errors.location_description}</p>}
        </div>
        <div>
          <label htmlFor="dt-d" className="label">Description</label>
          <textarea id="dt-d" className="input" rows={3} maxLength={2000} value={desc} onChange={(e) => setDesc(e.target.value)} />
          {errors.description && <p className="mt-1 text-xs text-red-700">{errors.description}</p>}
        </div>
        <div>
          <label htmlFor="dt-cat" className="label">
            {hasDet ? 'Damage category (optional override)' : 'Damage category (required)'}
          </label>
          <select id="dt-cat" className="input" value={category} onChange={(e) => setCategory(e.target.value as DamageCategory | '')} aria-invalid={Boolean(errors.damage_category)}>
            <option value="">{hasDet ? 'Use the highest-confidence detection' : 'Select a category'}</option>
            {CATEGORY_ORDER.map((c) => (
              <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>
            ))}
          </select>
          {errors.damage_category && <p className="mt-1 text-xs text-red-700">{errors.damage_category}</p>}
        </div>
        <div aria-live="polite">
          {formError && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{formError}</p>}
        </div>
        <button type="submit" className="btn-primary w-full sm:w-auto" disabled={busy}>
          {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />} Save as report
        </button>
      </form>
    </Card>
  )
}

function Results({ result }: { result: AnalysisResult }) {
  const [active, setActive] = useState<number | null>(null)
  const dets = result.detections
  return (
    <div className="space-y-5">
      {(result.is_demo || result.notice) && (
        <DemoNotice text={result.notice ?? 'DEMO MODE: sample detections, not real AI output.'} />
      )}
      <div className="grid gap-5 xl:grid-cols-5">
        <Card className="xl:col-span-3" title="Analysed image" subtitle="Hover or focus a row or box to link them.">
          <BboxImage
            originalUrl={result.image.url}
            annotatedUrl={result.annotated_image_url}
            detections={dets}
            activeIndex={active}
            onActive={setActive}
            alt="Uploaded road image with detected regions"
          />
        </Card>
        <div className="space-y-5 xl:col-span-2">
          <Card
            title="Summary"
            actions={
              result.is_demo ? (
                <span className="rounded border border-amber-300 bg-amber-50 px-2 py-0.5 text-2xs font-semibold uppercase tracking-wide text-amber-800">Demo mode</span>
              ) : (
                <span className="rounded border border-teal-200 bg-brand-tint px-2 py-0.5 text-2xs font-semibold uppercase tracking-wide text-brand-hover">Model inference</span>
              )
            }
          >
            <dl className="grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
              <div><dt className="text-xs text-ink-500">Detections</dt><dd className="num text-lg font-semibold">{dets.length}</dd></div>
              <div><dt className="text-xs text-ink-500">Threshold</dt><dd className="num text-lg font-semibold">{formatPercent(result.confidence_threshold)}</dd></div>
              <div className="col-span-2"><dt className="text-xs text-ink-500">Model</dt><dd className="break-words font-medium">{result.model.name}{result.model.version ? ` (${result.model.version})` : ''}</dd></div>
              <div><dt className="text-xs text-ink-500">Processing time</dt><dd className="num font-medium">{result.processing_ms} ms</dd></div>
              <div><dt className="text-xs text-ink-500">Image</dt><dd className="num font-medium">{result.image.width}×{result.image.height}, {formatBytes(result.image.size_bytes)}</dd></div>
            </dl>
          </Card>
          <Card title="Detections" bodyClassName="p-0">
            {dets.length === 0 ? (
              <div className="p-5 text-sm text-ink-500">
                <p className="font-medium text-ink">No damage detected above the threshold.</p>
                <p className="mt-1">
                  This only means the model found nothing at {formatPercent(result.confidence_threshold)} confidence or higher in this image. It does not confirm the road is in good condition. Try a lower threshold or inspect the road in person.
                </p>
              </div>
            ) : (
              <ul className="divide-y divide-line">
                {dets.map((d, i) => (
                  <li
                    key={i}
                    tabIndex={0}
                    onMouseEnter={() => setActive(i)}
                    onMouseLeave={() => setActive(null)}
                    onFocus={() => setActive(i)}
                    onBlur={() => setActive(null)}
                    className={`flex flex-wrap items-center justify-between gap-2 px-5 py-3 outline-none focus-visible:bg-canvas ${active === i ? 'bg-canvas' : ''}`}
                    style={{ boxShadow: active === i ? `inset 3px 0 0 ${categoryColor(d.category)}` : undefined }}
                  >
                    <div className="min-w-0">
                      <CategoryChip category={d.category} label={d.category_label} />
                      <p className="mt-1 break-words text-2xs text-ink-500">Model label: {d.raw_label}</p>
                    </div>
                    <ConfidenceBar value={d.confidence} color={categoryColor(d.category)} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
      <p className="flex items-start gap-2 rounded-lg border border-line bg-white px-4 py-3 text-sm text-ink">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-brand" aria-hidden />
        {result.disclaimer}
      </p>
      <SavePanel key={result.analysis_id} result={result} />
    </div>
  )
}

export default function Detect() {
  useTitle('AI Detection')
  const meta = useMeta()
  const { user } = useAuth()
  const { confidence: storedConf, setConfidence } = useSettings()
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<string | null>(null)
  const [fileError, setFileError] = useState<string | null>(null)
  const [dragging, setDragging] = useState(false)
  const [phase, setPhase] = useState<Phase>('idle')
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const inputRef = useRef<HTMLInputElement>(null)
  const abortRef = useRef<AbortController | null>(null)
  const elapsed = useElapsed(phase === 'analysing')

  const limits = meta.data?.limits
  const conf = clamp(storedConf ?? limits?.default_confidence ?? 0.25, limits?.min_confidence ?? 0.05, limits?.max_confidence ?? 0.95)

  useEffect(() => {
    if (!file) {
      setPreview(null)
      return
    }
    const url = URL.createObjectURL(file)
    setPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [file])
  useEffect(() => () => abortRef.current?.abort(), [])

  const choose = useCallback(
    (f: File | undefined | null) => {
      if (!f) return
      setResult(null)
      setError(null)
      setPhase('idle')
      const msg = limits ? validateImageFile(f, limits) : null
      if (msg) {
        setFile(null)
        setFileError(msg)
        return
      }
      setFileError(null)
      setFile(f)
    },
    [limits],
  )
  const clear = () => {
    abortRef.current?.abort()
    setFile(null)
    setFileError(null)
    setResult(null)
    setError(null)
    setPhase('idle')
    if (inputRef.current) inputRef.current.value = ''
  }

  const run = async () => {
    if (!file) return
    abortRef.current?.abort()
    const ac = new AbortController()
    abortRef.current = ac
    setPhase('analysing')
    setResult(null)
    setError(null)
    try {
      const r = await api.analyze(file, conf, ac.signal)
      setResult(r)
      setPhase('done')
    } catch (e) {
      if (e instanceof DOMException && e.name === 'AbortError') return
      setError(e instanceof ApiError ? e : new ApiError(0, 'network_error', 'Cannot reach the RoadEye server.'))
      setPhase('error')
    }
  }

  const onDrop = (e: DragEvent) => {
    e.preventDefault()
    setDragging(false)
    choose(e.dataTransfer.files?.[0])
  }
  const accept = useMemo(() => (limits?.accepted_mime_types ?? ['image/jpeg', 'image/png', 'image/webp']).join(','), [limits])
  const errMsg = error ? analysisErrorMessage(error) : null
  const minC = limits?.min_confidence ?? 0.05
  const maxC = limits?.max_confidence ?? 0.95
  const busy = phase === 'analysing'

  return (
    <>
      <PageHeader title="AI Detection" description="Upload a road photo to find visible damage. Results are preliminary and must be verified by a person." />

      <div className="grid gap-5 lg:grid-cols-5">
        <Card className="lg:col-span-3" title="1. Choose an image">
          {file && preview ? (
            <div className="space-y-3">
              <div className="flex justify-center rounded-lg bg-ink/5">
                <img src={preview} alt="Preview of the selected image" className="max-h-72 max-w-full rounded-lg object-contain" />
              </div>
              <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
                <p className="min-w-0 break-all"><span className="font-medium">{file.name}</span> <span className="num text-ink-500">({formatBytes(file.size)})</span></p>
                <div className="flex gap-2">
                  <button type="button" className="btn-secondary h-8" onClick={() => inputRef.current?.click()} disabled={busy}>Change image</button>
                  <button type="button" className="btn-ghost h-8" onClick={clear}><X className="h-4 w-4" aria-hidden /> Remove</button>
                </div>
              </div>
            </div>
          ) : (
            <div
              onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              className={`flex flex-col items-center rounded-xl border-2 border-dashed px-6 py-10 text-center transition-colors ${dragging ? 'border-brand bg-brand-tint' : 'border-line-strong bg-canvas/60'}`}
            >
              <UploadCloud className="mb-3 h-9 w-9 text-ink-400" aria-hidden />
              <p className="text-sm font-medium">Drag and drop a road photo here</p>
              <p className="mt-1 text-xs text-ink-500">
                {limits
                  ? `${limits.accepted_mime_types.map((m) => m.replace('image/', '').toUpperCase()).join(', ')} up to ${formatBytes(limits.max_upload_bytes)}`
                  : 'JPEG, PNG or WebP'}
              </p>
              <button type="button" className="btn-secondary mt-4" onClick={() => inputRef.current?.click()}>
                <ImagePlus className="h-4 w-4" aria-hidden /> Browse files
              </button>
            </div>
          )}
          <input
            ref={inputRef}
            type="file"
            accept={accept}
            className="sr-only"
            aria-label="Choose road image"
            data-testid="image-input"
            onChange={(e) => choose(e.target.files?.[0])}
          />
          {fileError && <p role="alert" className="mt-3 rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{fileError}</p>}
        </Card>

        <Card className="lg:col-span-2" title="2. Run analysis">
          <div>
            <div className="flex items-baseline justify-between">
              <label htmlFor="conf" className="label !mb-0">Confidence threshold</label>
              <span className="num text-sm font-semibold">{formatPercent(conf)}</span>
            </div>
            <input
              id="conf"
              type="range"
              min={minC}
              max={maxC}
              step={0.01}
              value={conf}
              onChange={(e) => setConfidence(Number(e.target.value))}
              disabled={busy}
              className="mt-2 w-full accent-brand"
              aria-describedby="conf-help"
            />
            <p id="conf-help" className="mt-1 text-xs text-ink-500">Lower values find more possible damage but include more false alarms. Your choice is remembered.</p>
          </div>
          {!user && (
            <p className="mt-4 flex items-start gap-2 rounded-lg bg-canvas px-3 py-2 text-xs text-ink-500">
              <Info className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden />
              <span>Sign in to run an analysis. <Link to="/login" state={{ from: '/detect' }} className="font-medium text-brand-hover underline">Sign in</Link></span>
            </p>
          )}
          <button type="button" className="btn-primary mt-4 w-full" onClick={run} disabled={!file || busy || !user}>
            {busy ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden /> : <ScanSearch className="h-4 w-4" aria-hidden />}
            {busy ? 'Analysing…' : result || error ? 'Run analysis again' : 'Run AI analysis'}
          </button>
          <div aria-live="polite" className="mt-4">
            {phase === 'idle' && <p className="text-xs text-ink-500">{file ? 'Ready. Run the analysis when you are happy with the threshold.' : 'Choose an image to begin.'}</p>}
            {busy && (
              <div>
                <div className="h-1.5 overflow-hidden rounded-full bg-line" role="progressbar" aria-label="Analysing image">
                  <div className="animate-indeterminate h-full w-1/3 rounded-full bg-brand" />
                </div>
                <p className="num mt-2 text-xs text-ink-500">Analysing image… {formatElapsed(elapsed)}</p>
              </div>
            )}
            {phase === 'done' && result && (
              <p className="flex items-center gap-1.5 text-xs text-ink-500">
                <CheckCircle2 className="h-4 w-4 text-brand" aria-hidden />
                Analysis finished: {result.detections.length} detection{result.detections.length === 1 ? '' : 's'}.
              </p>
            )}
          </div>
        </Card>
      </div>

      <div className="mt-5" aria-live="polite">
        {phase === 'error' && errMsg && (
          <div role="alert" className="flex items-start gap-3 rounded-xl border border-red-200 bg-red-50/60 p-5">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" aria-hidden />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-red-900">{errMsg.title}</p>
              <p className="mt-0.5 break-words text-sm text-red-800">{errMsg.body}</p>
              {errMsg.retry && (
                <button type="button" onClick={run} className="btn-secondary mt-3 h-8">
                  <RotateCw className="h-3.5 w-3.5" aria-hidden /> Retry
                </button>
              )}
            </div>
          </div>
        )}
        {phase === 'error' && !errMsg && <ErrorCard error={error} onRetry={run} title="Analysis failed" />}
      </div>

      {phase === 'done' && result && (
        <div className="mt-5">
          <Results result={result} />
        </div>
      )}
    </>
  )
}
