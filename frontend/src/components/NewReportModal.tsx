import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { Modal } from './ui'
import LocationField from './LocationField'
import type { LatLng } from './maps'
import { api, ApiError } from '../lib/api'
import { useMeta } from '../lib/queries'
import { CATEGORY_LABEL, CATEGORY_ORDER } from '../lib/categories'
import type { DamageCategory } from '../lib/types'
import { useToast } from './Toast'

const FALLBACK_CENTER = { lat: 37.95, lng: 58.38 }

export default function NewReportModal({ open, onClose }: { open: boolean; onClose: () => void }) {
  const meta = useMeta()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const toast = useToast()
  const [category, setCategory] = useState<DamageCategory | ''>('')
  const [loc, setLoc] = useState<LatLng | null>(null)
  const [locDesc, setLocDesc] = useState('')
  const [desc, setDesc] = useState('')
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const errs: Record<string, string> = {}
    if (!category) errs.damage_category = 'Choose the type of damage.'
    if (!loc) errs.latitude = 'Place the report on the map or enter coordinates.'
    setErrors(errs)
    setFormError(null)
    if (Object.keys(errs).length || !category || !loc) return
    setBusy(true)
    try {
      const r = await api.createReport({
        damage_category: category,
        latitude: loc.lat,
        longitude: loc.lng,
        location_description: locDesc.trim() || undefined,
        description: desc.trim() || undefined,
      })
      await qc.invalidateQueries({ queryKey: ['reports'] })
      await qc.invalidateQueries({ queryKey: ['stats'] })
      toast.success(`Report ${r.code} created.`)
      onClose()
      navigate(`/reports/${r.id}`)
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.details) setErrors(err.details)
        setFormError(err.status === 401 ? 'Your session expired. Sign in again to save this report.' : err.message)
      } else setFormError('Could not save the report.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <Modal open={open} onClose={onClose} title="New manual report" wide>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <p className="rounded-lg bg-canvas px-3 py-2 text-xs text-ink-500">
          Manual reports have no image and no AI confidence. They record a location and a damage type observed by a person.
        </p>
        <div>
          <label htmlFor="nr-cat" className="label">Damage category (required)</label>
          <select id="nr-cat" className="input" value={category} onChange={(e) => setCategory(e.target.value as DamageCategory | '')} aria-invalid={Boolean(errors.damage_category)}>
            <option value="">Select a category</option>
            {CATEGORY_ORDER.map((c) => (
              <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>
            ))}
          </select>
          {errors.damage_category && <p className="mt-1 text-xs text-red-700">{errors.damage_category}</p>}
        </div>
        <LocationField
          idPrefix="nr"
          value={loc}
          onChange={setLoc}
          center={meta.data?.map.default_center ?? FALLBACK_CENTER}
          zoom={meta.data?.map.default_zoom ?? 12}
          errors={{ latitude: errors.latitude, longitude: errors.longitude }}
        />
        <div>
          <label htmlFor="nr-ld" className="label">Location description</label>
          <input id="nr-ld" className="input" maxLength={300} value={locDesc} onChange={(e) => setLocDesc(e.target.value)} placeholder="Street, landmark or intersection" />
          {errors.location_description && <p className="mt-1 text-xs text-red-700">{errors.location_description}</p>}
        </div>
        <div>
          <label htmlFor="nr-d" className="label">Description</label>
          <textarea id="nr-d" className="input" rows={3} maxLength={2000} value={desc} onChange={(e) => setDesc(e.target.value)} />
          {errors.description && <p className="mt-1 text-xs text-red-700">{errors.description}</p>}
        </div>
        <div aria-live="polite">{formError && <p role="alert" className="rounded-lg bg-red-50 px-3 py-2 text-sm text-red-800">{formError}</p>}</div>
        <div className="flex justify-end gap-2">
          <button type="button" className="btn-secondary" onClick={onClose}>Cancel</button>
          <button type="submit" className="btn-primary" disabled={busy}>
            {busy && <Loader2 className="h-4 w-4 animate-spin" aria-hidden />} Create report
          </button>
        </div>
      </form>
    </Modal>
  )
}
