import { useEffect, useMemo, useRef } from 'react'
import { CircleMarker, MapContainer, Marker, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import L from 'leaflet'
import { OSM_ATTRIBUTION, OSM_URL, categoryIcon, pinIcon } from '../lib/leaflet'
import type { DamageCategory } from '../lib/types'

export function Tiles() {
  return <TileLayer url={OSM_URL} attribution={OSM_ATTRIBUTION} maxZoom={19} />
}

export interface LatLng {
  lat: number
  lng: number
}

function ClickHandler({ onPick }: { onPick: (p: LatLng) => void }) {
  useMapEvents({ click: (e) => onPick({ lat: e.latlng.lat, lng: e.latlng.lng }) })
  return null
}

function Follow({ value }: { value: LatLng | null }) {
  const map = useMap()
  const last = useRef<LatLng | null>(null)
  useEffect(() => {
    if (!value) return
    const prev = last.current
    last.current = value
    if (prev && prev.lat === value.lat && prev.lng === value.lng) return
    if (!map.getBounds().pad(-0.1).contains([value.lat, value.lng])) map.setView([value.lat, value.lng], Math.max(map.getZoom(), 14))
  }, [value, map])
  return null
}

/** Click to place, drag to adjust. */
export function PickerMap({
  value,
  onChange,
  center,
  zoom,
  height = 260,
}: {
  value: LatLng | null
  onChange: (p: LatLng) => void
  center: LatLng
  zoom: number
  height?: number
}) {
  return (
    <div style={{ height }} className="overflow-hidden rounded-lg border border-line" role="application" aria-label="Location map. Click to place the marker.">
      <MapContainer center={value ?? center} zoom={value ? 15 : zoom} className="h-full w-full" scrollWheelZoom={false}>
        <Tiles />
        <ClickHandler onPick={onChange} />
        <Follow value={value} />
        {value && (
          <Marker
            position={[value.lat, value.lng]}
            icon={pinIcon}
            draggable
            eventHandlers={{
              dragend: (e) => {
                const ll = (e.target as L.Marker).getLatLng()
                onChange({ lat: ll.lat, lng: ll.lng })
              },
            }}
          />
        )}
      </MapContainer>
    </div>
  )
}

export function MiniMap({ lat, lng, category, demo, height = 200 }: { lat: number; lng: number; category: DamageCategory; demo: boolean; height?: number }) {
  return (
    <div style={{ height }} className="overflow-hidden rounded-lg border border-line">
      <MapContainer center={[lat, lng]} zoom={15} className="h-full w-full" scrollWheelZoom={false}>
        <Tiles />
        <Marker position={[lat, lng]} icon={categoryIcon(category, demo, false)} keyboard={false} />
      </MapContainer>
    </div>
  )
}

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap()
  useEffect(() => {
    if (points.length === 0) return
    if (points.length === 1) map.setView(points[0], 14)
    else map.fitBounds(L.latLngBounds(points), { padding: [30, 30], maxZoom: 15 })
  }, [points, map])
  return null
}

export function BubbleMap({
  cells,
  center,
  zoom,
  height = 340,
}: {
  cells: { latitude: number; longitude: number; count: number; label: string }[]
  center: LatLng
  zoom: number
  height?: number
}) {
  const max = Math.max(1, ...cells.map((c) => c.count))
  const points = useMemo<[number, number][]>(() => cells.map((c) => [c.latitude, c.longitude]), [cells])
  return (
    <div style={{ height }} className="overflow-hidden rounded-lg border border-line">
      <MapContainer center={[center.lat, center.lng]} zoom={zoom} className="h-full w-full" scrollWheelZoom={false}>
        <Tiles />
        <FitBounds points={points} />
        {cells.map((c, i) => (
          <CircleMarker
            key={i}
            center={[c.latitude, c.longitude]}
            radius={8 + 22 * Math.sqrt(c.count / max)}
            pathOptions={{ color: '#0F766E', weight: 2, fillColor: '#0F766E', fillOpacity: 0.35 }}
          >
            <Tooltip>
              {c.label || 'Unlabelled area'}: {c.count} report{c.count === 1 ? '' : 's'}
            </Tooltip>
            <Popup>
              <strong>{c.label || 'Unlabelled area'}</strong>
              <br />
              {c.count} report{c.count === 1 ? '' : 's'}
            </Popup>
          </CircleMarker>
        ))}
      </MapContainer>
    </div>
  )
}
