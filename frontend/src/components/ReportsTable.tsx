import { Link, useNavigate } from 'react-router-dom'
import { ArrowDown, ArrowUp, Search } from 'lucide-react'
import type { Report } from '../lib/types'
import { CategoryChip, DemoBadge, Skeleton, StatusBadge } from './ui'
import { formatDate, formatPercent } from '../lib/format'
import type { SortKey, SortOrder } from '../lib/reportParams'

function SortTh({
  label,
  k,
  sort,
  order,
  onSort,
}: {
  label: string
  k: SortKey
  sort?: SortKey
  order?: SortOrder
  onSort?: (k: SortKey) => void
}) {
  if (!onSort) return <th scope="col" className="th">{label}</th>
  const active = sort === k
  return (
    <th scope="col" className="th" aria-sort={active ? (order === 'asc' ? 'ascending' : 'descending') : 'none'}>
      <button type="button" onClick={() => onSort(k)} className="inline-flex items-center gap-1 rounded uppercase tracking-wider focus-ring hover:text-ink">
        {label}
        {active ? (order === 'asc' ? <ArrowUp className="h-3 w-3" aria-hidden /> : <ArrowDown className="h-3 w-3" aria-hidden />) : null}
      </button>
    </th>
  )
}

export default function ReportsTable({
  items,
  loading,
  sort,
  order,
  onSort,
  emptyHint,
}: {
  items: Report[] | undefined
  loading?: boolean
  sort?: SortKey
  order?: SortOrder
  onSort?: (k: SortKey) => void
  emptyHint?: string
}) {
  const navigate = useNavigate()
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[760px] border-collapse">
        <caption className="sr-only">Road damage reports</caption>
        <thead className="border-b border-line bg-canvas/60">
          <tr>
            <th scope="col" className="th">Report</th>
            <th scope="col" className="th">Category</th>
            <th scope="col" className="th">Location</th>
            <SortTh label="Date" k="created_at" sort={sort} order={order} onSort={onSort} />
            <SortTh label="Confidence" k="confidence" sort={sort} order={order} onSort={onSort} />
            <th scope="col" className="th">Status</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {loading && !items
            ? Array.from({ length: 6 }, (_, i) => (
                <tr key={i}>
                  {Array.from({ length: 6 }, (_, j) => (
                    <td key={j} className="td"><Skeleton className="h-4 w-full max-w-[120px]" /></td>
                  ))}
                </tr>
              ))
            : items?.map((r) => (
                <tr key={r.id} onClick={() => navigate(`/reports/${r.id}`)} className="cursor-pointer hover:bg-canvas/70">
                  <td className="td whitespace-nowrap">
                    <span className="flex items-center gap-2">
                      <Link to={`/reports/${r.id}`} onClick={(e) => e.stopPropagation()} className="num rounded font-semibold text-brand-hover hover:underline focus-ring">
                        {r.code}
                      </Link>
                      {r.is_demo && <DemoBadge />}
                    </span>
                  </td>
                  <td className="td"><CategoryChip category={r.damage_category} label={r.category_label} size="sm" /></td>
                  <td className="td max-w-[260px]">
                    <span className="block truncate" title={r.location_description}>
                      {r.location_description || <span className="text-ink-400">No description</span>}
                    </span>
                  </td>
                  <td className="td num whitespace-nowrap text-ink-700">{formatDate(r.created_at)}</td>
                  <td className="td num text-ink-700">{r.confidence === null ? <span className="text-ink-400" title="Manual report: no model confidence">n/a</span> : formatPercent(r.confidence)}</td>
                  <td className="td"><StatusBadge status={r.verification_status} /></td>
                </tr>
              ))}
        </tbody>
      </table>
      {items && items.length === 0 && (
        <div className="flex flex-col items-center px-6 py-12 text-center">
          <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-full bg-canvas text-ink-400">
            <Search className="h-5 w-5" aria-hidden />
          </div>
          <p className="text-sm font-semibold">No reports found</p>
          <p className="mt-1 max-w-sm text-sm text-ink-500">{emptyHint ?? 'No reports match these filters.'}</p>
        </div>
      )}
    </div>
  )
}
