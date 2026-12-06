import L from 'leaflet'
import type { DamageCategory } from './types'
import { CATEGORY_COLOR, CATEGORY_GLYPH } from './categories'

export const OSM_URL = 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png'
export const OSM_ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors'

const cache = new Map<string, L.DivIcon>()

/** Category-coloured marker; shape + glyph differ per category, demo records get a dashed ring. */
export function categoryIcon(cat: DamageCategory, demo: boolean, selected: boolean): L.DivIcon {
  const key = `${cat}|${demo}|${selected}`
  const hit = cache.get(key)
  if (hit) return hit
  const color = CATEGORY_COLOR[cat] ?? CATEGORY_COLOR.other_damage
  const shape: Record<DamageCategory, string> = {
    pothole: 'border-radius:50%;width:26px;height:26px',
    longitudinal_crack: 'border-radius:8px;width:20px;height:30px',
    transverse_crack: 'border-radius:8px;width:30px;height:20px',
    alligator_crack: 'border-radius:4px;width:26px;height:26px',
    other_damage: 'border-radius:4px;width:22px;height:22px;transform:rotate(45deg)',
  }
  const glyphStyle = cat === 'other_damage' ? 'transform:rotate(-45deg);' : ''
  const ring = demo ? 'outline:2px dashed #92400E;outline-offset:3px;' : ''
  const sel = selected ? 'box-shadow:0 0 0 3px #fff,0 0 0 6px #0B1F3A;' : 'box-shadow:0 1px 4px rgba(11,31,58,.4);'
  const html = `<div style="${shape[cat]};background:${color};border:2px solid #fff;${sel}${ring}display:flex;align-items:center;justify-content:center;color:#fff;font:700 13px/1 Inter,sans-serif;"><span style="${glyphStyle}">${CATEGORY_GLYPH[cat]}</span></div>`
  const icon = L.divIcon({ className: 're-marker', html, iconSize: [34, 34], iconAnchor: [17, 17], popupAnchor: [0, -16] })
  cache.set(key, icon)
  return icon
}

export const pinIcon = L.divIcon({
  className: 're-marker',
  html: `<div style="width:26px;height:26px;border-radius:50% 50% 50% 0;transform:rotate(-45deg);background:#0F766E;border:3px solid #fff;box-shadow:0 2px 6px rgba(11,31,58,.45)"><div style="width:8px;height:8px;border-radius:50%;background:#fff;margin:7px"></div></div>`,
  iconSize: [26, 26],
  iconAnchor: [13, 26],
})
