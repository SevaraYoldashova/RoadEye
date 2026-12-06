import { ChevronLeft, ChevronRight } from 'lucide-react'
import { formatNumber } from '../lib/format'

export default function Pagination({
  page,
  pageSize,
  total,
  totalPages,
  onPage,
}: {
  page: number
  pageSize: number
  total: number
  totalPages: number
  onPage: (p: number) => void
}) {
  if (total === 0) return null
  const from = (page - 1) * pageSize + 1
  const to = Math.min(total, page * pageSize)
  return (
    <nav aria-label="Pagination" className="flex flex-wrap items-center justify-between gap-3 border-t border-line px-4 py-3">
      <p className="num text-xs text-ink-500">
        Showing {formatNumber(from)}-{formatNumber(to)} of {formatNumber(total)}
      </p>
      <div className="flex items-center gap-2">
        <button type="button" className="btn-secondary h-8 px-2.5" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page">
          <ChevronLeft className="h-4 w-4" aria-hidden />
        </button>
        <span className="num text-xs text-ink-500" aria-current="page">
          Page {page} of {Math.max(totalPages, 1)}
        </span>
        <button type="button" className="btn-secondary h-8 px-2.5" disabled={page >= totalPages} onClick={() => onPage(page + 1)} aria-label="Next page">
          <ChevronRight className="h-4 w-4" aria-hidden />
        </button>
      </div>
    </nav>
  )
}
