const dateFmt = new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short', year: 'numeric' })
const dateTimeFmt = new Intl.DateTimeFormat('en-GB', {
  day: '2-digit',
  month: 'short',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})
const shortFmt = new Intl.DateTimeFormat('en-GB', { day: '2-digit', month: 'short' })
const numFmt = new Intl.NumberFormat('en-US')

export function formatDate(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '-' : dateFmt.format(d)
}
export function formatDateTime(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '-' : dateTimeFmt.format(d)
}
/** For chart axes: "2026-11-01" -> "01 Nov". Parsed as a calendar date, no timezone shift. */
export function formatDay(isoDate: string): string {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(isoDate)
  if (!m) return isoDate
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), 12))
  return shortFmt.format(d)
}
export function formatNumber(n: number): string {
  return numFmt.format(n)
}
export function formatPercent(conf: number | null | undefined, digits = 0): string {
  if (conf === null || conf === undefined || Number.isNaN(conf)) return '-'
  return `${(conf * 100).toFixed(digits)}%`
}
export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}
export function formatCoord(n: number): string {
  return n.toFixed(5)
}
export function formatElapsed(ms: number): string {
  const s = Math.floor(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}
