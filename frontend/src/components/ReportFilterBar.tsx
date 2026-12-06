import { useEffect, useState, type ReactNode } from 'react'
import { Search } from 'lucide-react'
import { CATEGORY_LABEL, CATEGORY_ORDER, STATUS_LABEL, STATUS_ORDER } from '../lib/categories'

export default function ReportFilterBar({
  search,
  category,
  status,
  onChange,
  children,
}: {
  search: string
  category: string
  status: string
  onChange: (patch: { search?: string; category?: string; status?: string }) => void
  children?: ReactNode
}) {
  const [text, setText] = useState(search)
  useEffect(() => setText(search), [search])
  useEffect(() => {
    if (text === search) return
    const t = window.setTimeout(() => onChange({ search: text }), 350)
    return () => window.clearTimeout(t)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [text])
  return (
    <div className="flex flex-wrap items-end gap-3 border-b border-line px-4 py-3">
      <div className="min-w-[180px] flex-1">
        <label htmlFor="rf-search" className="label">Search</label>
        <div className="relative">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-400" aria-hidden />
          <input id="rf-search" className="input pl-9" value={text} onChange={(e) => setText(e.target.value)} placeholder="Code, location or type" />
        </div>
      </div>
      <div>
        <label htmlFor="rf-cat" className="label">Category</label>
        <select id="rf-cat" className="input pr-8" value={category} onChange={(e) => onChange({ category: e.target.value })}>
          <option value="">All categories</option>
          {CATEGORY_ORDER.map((c) => (
            <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>
          ))}
        </select>
      </div>
      <div>
        <label htmlFor="rf-status" className="label">Status</label>
        <select id="rf-status" className="input pr-8" value={status} onChange={(e) => onChange({ status: e.target.value })}>
          <option value="">All statuses</option>
          {STATUS_ORDER.map((s) => (
            <option key={s} value={s}>{STATUS_LABEL[s]}</option>
          ))}
        </select>
      </div>
      {children}
    </div>
  )
}
