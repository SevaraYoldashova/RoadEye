import { useEffect, useState } from 'react'
import { LocateFixed, Loader2 } from 'lucide-react'
import { PickerMap, type LatLng } from './maps'
import { parseCoord } from '../lib/validation'
import { formatCoord } from '../lib/format'

/** Map picker + "use my location" + manual lat/lng inputs, all kept in sync. */
export default function LocationField({
  value,
  onChange,
  center,
  zoom,
  errors,
  idPrefix = 'loc',
}: {
  value: LatLng | null
  onChange: (v: LatLng | null) => void
  center: LatLng
  zoom: number
  errors?: { latitude?: string; longitude?: string }
  idPrefix?: string
}) {
  const [lat, setLat] = useState(value ? formatCoord(value.lat) : '')
  const [lng, setLng] = useState(value ? formatCoord(value.lng) : '')
  const [locating, setLocating] = useState(false)
  const [geoMsg, setGeoMsg] = useState<string | null>(null)
  const [textError, setTextError] = useState<string | null>(null)

  // map -> inputs
  useEffect(() => {
    if (!value) return
    const pl = parseCoord(lat, 'lat')
    const pg = parseCoord(lng, 'lng')
    if (pl !== null && pg !== null && Math.abs(pl - value.lat) < 5e-6 && Math.abs(pg - value.lng) < 5e-6) return
    setLat(formatCoord(value.lat))
    setLng(formatCoord(value.lng))
    setTextError(null)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value])

  const commit = (la: string, ln: string) => {
    if (la.trim() === '' && ln.trim() === '') {
      setTextError(null)
      onChange(null)
      return
    }
    const a = parseCoord(la, 'lat')
    const b = parseCoord(ln, 'lng')
    if (a === null || b === null) {
      setTextError(
        a === null && la.trim() !== '' ? 'Latitude must be a number between -90 and 90.' : b === null && ln.trim() !== '' ? 'Longitude must be a number between -180 and 180.' : null,
      )
      return
    }
    setTextError(null)
    onChange({ lat: a, lng: b })
  }

  const locate = () => {
    setGeoMsg(null)
    if (!('geolocation' in navigator)) {
      setGeoMsg('Your browser does not support location lookup. Click the map or type coordinates instead.')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false)
        onChange({ lat: pos.coords.latitude, lng: pos.coords.longitude })
      },
      (err) => {
        setLocating(false)
        setGeoMsg(
          err.code === err.PERMISSION_DENIED
            ? 'Location access was declined. Click the map or type coordinates instead.'
            : 'Your location could not be determined. Click the map or type coordinates instead.',
        )
      },
      { enableHighAccuracy: false, timeout: 10_000 },
    )
  }

  const latErr = errors?.latitude
  const lngErr = errors?.longitude
  return (
    <div className="space-y-3">
      <PickerMap value={value} onChange={onChange} center={center} zoom={zoom} />
      <p className="text-xs text-ink-500">Click the map to place a marker, then drag it to fine-tune.</p>
      <div className="grid grid-cols-2 gap-3">
        <div>
          <label htmlFor={`${idPrefix}-lat`} className="label">Latitude</label>
          <input
            id={`${idPrefix}-lat`}
            className="input num"
            inputMode="decimal"
            value={lat}
            onChange={(e) => {
              setLat(e.target.value)
              commit(e.target.value, lng)
            }}
            aria-invalid={Boolean(latErr)}
            placeholder="e.g. 37.95"
          />
          {latErr && <p className="mt-1 text-xs text-red-700">{latErr}</p>}
        </div>
        <div>
          <label htmlFor={`${idPrefix}-lng`} className="label">Longitude</label>
          <input
            id={`${idPrefix}-lng`}
            className="input num"
            inputMode="decimal"
            value={lng}
            onChange={(e) => {
              setLng(e.target.value)
              commit(lat, e.target.value)
            }}
            aria-invalid={Boolean(lngErr)}
            placeholder="e.g. 58.38"
          />
          {lngErr && <p className="mt-1 text-xs text-red-700">{lngErr}</p>}
        </div>
      </div>
      {textError && <p role="alert" className="text-xs text-red-700">{textError}</p>}
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" className="btn-secondary h-8" onClick={locate} disabled={locating}>
          {locating ? <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden /> : <LocateFixed className="h-3.5 w-3.5" aria-hidden />}
          Use my location
        </button>
        {geoMsg && <p role="status" className="text-xs text-ink-500">{geoMsg}</p>}
      </div>
    </div>
  )
}
