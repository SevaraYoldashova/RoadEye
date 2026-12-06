import { useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Layers, ScanSearch, ShieldCheck, Waypoints, CircleDot } from 'lucide-react'
import { Card, ErrorCard, EmptyState, PageHeader, Skeleton, Switch } from '../components/ui'
import { CategoryDonut, HBarChart, TimelineChart } from '../components/charts'
import ReportsTable from '../components/ReportsTable'
import ReportFilterBar from '../components/ReportFilterBar'
import Pagination from '../components/Pagination'
import { useSettings } from '../lib/settings'
import { useReports, useStats } from '../lib/queries'
import { formatNumber } from '../lib/format'
import { useTitle } from '../hooks/useTitle'

function StatCard({ label, value, icon, tint, loading }: { label: string; value?: number; icon: ReactNode; tint: string; loading: boolean }) {
  return (
    <div className="card flex items-center gap-4 p-5">
      <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl" style={{ backgroundColor: tint }}>
        {icon}
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-ink-500">{label}</p>
        {loading ? <Skeleton className="mt-1.5 h-7 w-16" /> : <p className="num text-2xl font-semibold leading-8">{formatNumber(value ?? 0)}</p>}
      </div>
    </div>
  )
}

const PAGE_SIZE = 8

export default function Overview() {
  useTitle('Overview')
  const { includeDemo, setIncludeDemo } = useSettings()
  const stats = useStats(includeDemo)
  const [f, setF] = useState({ search: '', category: '', status: '', page: 1 })
  const reports = useReports({
    search: f.search.trim() || undefined,
    category: f.category || undefined,
    status: f.status || undefined,
    include_demo: includeDemo,
    page: f.page,
    page_size: PAGE_SIZE,
  })
  const s = stats.data
  const hasAny = (s?.totals.total_reports ?? 0) > 0
  const filtered = Boolean(f.search || f.category || f.status)

  return (
    <>
      <PageHeader
        title="Overview"
        description="Road damage reports across the monitored network."
        actions={
          <Switch checked={includeDemo} onChange={setIncludeDemo} label="Include demo data" />
        }
      />
      <p className="-mt-3 mb-5 text-xs text-ink-500" aria-live="polite">
        {includeDemo
          ? s
            ? s.totals.demo_reports > 0
              ? `Figures include ${formatNumber(s.totals.demo_reports)} demonstration report${s.totals.demo_reports === 1 ? '' : 's'}, which are sample records and not real road observations.`
              : 'No demonstration reports are present.'
            : 'Demonstration data is included.'
          : 'Showing real records only. Demonstration data is hidden.'}
      </p>

      {stats.isError ? (
        <ErrorCard error={stats.error} onRetry={() => stats.refetch()} title="Could not load dashboard statistics" />
      ) : (
        <>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <StatCard loading={stats.isLoading} label="Total Reports" value={s?.totals.total_reports} tint="#E6F4F1" icon={<Layers className="h-5 w-5 text-brand" aria-hidden />} />
            <StatCard loading={stats.isLoading} label="Detected Potholes" value={s?.totals.potholes} tint="#FEF0EF" icon={<CircleDot className="h-5 w-5 text-cat-pothole" aria-hidden />} />
            <StatCard loading={stats.isLoading} label="Detected Cracks" value={s?.totals.cracks} tint="#FEF5E6" icon={<Waypoints className="h-5 w-5 text-cat-longitudinal" aria-hidden />} />
            <StatCard loading={stats.isLoading} label="Verified Reports" value={s?.totals.verified} tint="#DCFCE7" icon={<ShieldCheck className="h-5 w-5 text-green-600" aria-hidden />} />
          </div>

          {stats.isLoading ? (
            <div className="mt-5 grid gap-5 lg:grid-cols-3">
              <Skeleton className="h-72 lg:col-span-2" />
              <Skeleton className="h-72" />
              <Skeleton className="h-72 lg:col-span-3" />
            </div>
          ) : !hasAny ? (
            <div className="card mt-5">
              <EmptyState
                icon={<ScanSearch className="h-5 w-5" aria-hidden />}
                title="No reports yet"
                action={<Link to="/detect" className="btn-primary">Analyse a road image</Link>}
              >
                {includeDemo ? 'There are no reports in the system yet.' : 'There are no real reports yet. Turn on demo data to see sample records, or analyse a road image to create the first report.'}
              </EmptyState>
            </div>
          ) : (
            s && (
              <div className="mt-5 grid gap-5 lg:grid-cols-3">
                <Card title="Reports over time" subtitle="Last 30 days" className="lg:col-span-2">
                  <TimelineChart data={s.over_time} />
                </Card>
                <Card title="Damage categories" subtitle="Share of all reports">
                  <CategoryDonut data={s.categories} />
                </Card>
                <Card title="Reports by location" subtitle="Top locations by report count" className="lg:col-span-3">
                  {s.locations.length === 0 ? (
                    <p className="py-6 text-center text-sm text-ink-500">No reports have a location description yet.</p>
                  ) : (
                    <HBarChart data={s.locations} />
                  )}
                </Card>
              </div>
            )
          )}
        </>
      )}

      <section className="card mt-5 overflow-hidden" aria-labelledby="recent-h">
        <header className="flex items-center justify-between px-5 pt-4">
          <h2 id="recent-h" className="text-sm font-semibold">Recent reports</h2>
          <Link to="/reports" className="text-xs font-medium text-brand-hover hover:underline">View all</Link>
        </header>
        <div className="mt-3">
          <ReportFilterBar
            search={f.search}
            category={f.category}
            status={f.status}
            onChange={(p) => setF((o) => ({ ...o, ...p, page: 1 }))}
          />
        </div>
        {reports.isError ? (
          <div className="p-5"><ErrorCard error={reports.error} onRetry={() => reports.refetch()} title="Could not load reports" /></div>
        ) : (
          <>
            <ReportsTable
              items={reports.data?.items}
              loading={reports.isLoading}
              emptyHint={filtered ? 'No reports match these filters. Try clearing the search or filters.' : 'Reports will appear here once images are analysed or entered manually.'}
            />
            {reports.data && (
              <Pagination page={reports.data.page} pageSize={reports.data.page_size} total={reports.data.total} totalPages={reports.data.total_pages} onPage={(p) => setF((o) => ({ ...o, page: p }))} />
            )}
          </>
        )}
      </section>
    </>
  )
}
