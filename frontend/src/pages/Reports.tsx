import { useState } from 'react'
import { useLocation, useNavigate, useSearchParams } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { Card, ErrorCard, PageHeader, Switch } from '../components/ui'
import ReportsTable from '../components/ReportsTable'
import ReportFilterBar from '../components/ReportFilterBar'
import Pagination from '../components/Pagination'
import NewReportModal from '../components/NewReportModal'
import { useReports } from '../lib/queries'
import { useSettings } from '../lib/settings'
import { useAuth } from '../lib/auth'
import { filtersToParams, filtersToQuery, parseFilters, type ReportFilters, type SortKey } from '../lib/reportParams'
import { useTitle } from '../hooks/useTitle'

const PAGE_SIZE = 20

export default function Reports() {
  useTitle('Reports')
  const [sp, setSp] = useSearchParams()
  const { includeDemo } = useSettings()
  const { user } = useAuth()
  const navigate = useNavigate()
  const loc = useLocation()
  const [modal, setModal] = useState(false)
  const f = parseFilters(sp)
  const effectiveDemo = f.includeDemo ?? includeDemo
  const q = useReports(filtersToQuery(f, includeDemo, PAGE_SIZE))

  const update = (patch: Partial<ReportFilters>, resetPage = true) =>
    setSp(filtersToParams({ ...f, ...patch, page: resetPage ? 1 : (patch.page ?? f.page) }), { replace: true })

  const onSort = (k: SortKey) => {
    if (f.sort === k) update({ order: f.order === 'asc' ? 'desc' : 'asc' })
    else update({ sort: k, order: 'desc' })
  }
  const filtered = Boolean(f.search || f.category || f.status)

  return (
    <>
      <PageHeader
        title="Reports"
        description="Every road damage report, from AI analysis or manual entry."
        actions={
          <button
            type="button"
            className="btn-primary"
            onClick={() => (user ? setModal(true) : navigate('/login', { state: { from: loc.pathname + loc.search } }))}
          >
            <Plus className="h-4 w-4" aria-hidden /> New manual report
          </button>
        }
      />
      <Card bodyClassName="p-0" className="overflow-hidden">
        <ReportFilterBar search={f.search} category={f.category} status={f.status} onChange={(p) => update(p)}>
          <div className="pb-1.5">
            <Switch checked={effectiveDemo} onChange={(v) => update({ includeDemo: v })} label="Include demo data" />
          </div>
        </ReportFilterBar>
        {q.isError ? (
          <div className="p-5"><ErrorCard error={q.error} onRetry={() => q.refetch()} title="Could not load reports" /></div>
        ) : (
          <>
            <div aria-busy={q.isFetching}>
              <ReportsTable
                items={q.data?.items}
                loading={q.isLoading}
                sort={f.sort}
                order={f.order}
                onSort={onSort}
                emptyHint={filtered ? 'No reports match these filters. Try clearing the search or filters.' : effectiveDemo ? 'There are no reports yet.' : 'There are no real reports yet. Include demo data to see sample records.'}
              />
            </div>
            {q.data && <Pagination page={q.data.page} pageSize={q.data.page_size} total={q.data.total} totalPages={q.data.total_pages} onPage={(p) => update({ page: p }, false)} />}
          </>
        )}
      </Card>
      {modal && <NewReportModal open onClose={() => setModal(false)} />}
    </>
  )
}
