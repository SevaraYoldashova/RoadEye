import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { FlaskConical } from 'lucide-react'
import { Card, EmptyState, ErrorCard, PageHeader, Segmented, Skeleton, Switch } from '../components/ui'
import { CategoryBars, Histogram, StatusBars, TimelineChart } from '../components/charts'
import { BubbleMap } from '../components/maps'
import { api } from '../lib/api'
import { qk, useMeta } from '../lib/queries'
import { useSettings } from '../lib/settings'
import { formatNumber } from '../lib/format'
import { useTitle } from '../hooks/useTitle'

export default function Analytics() {
  useTitle('Analytics')
  const { includeDemo, setIncludeDemo } = useSettings()
  const meta = useMeta()
  const [days, setDays] = useState(30)
  const [gran, setGran] = useState<'day' | 'week'>('day')
  const q = useQuery({
    queryKey: qk.analytics(includeDemo, days, gran),
    queryFn: ({ signal }) => api.analytics(includeDemo, days, gran, signal),
  })
  const d = q.data
  const center = meta.data?.map.default_center ?? { lat: 37.95, lng: 58.38 }
  const total = d?.categories.reduce((a, c) => a + c.count, 0) ?? 0
  const ranked = d ? [...d.geographic].sort((a, b) => b.count - a.count) : []
  const withConf = d?.confidence_distribution.reduce((a, c) => a + c.count, 0) ?? 0

  return (
    <>
      <PageHeader
        title="Analytics"
        description="Patterns in reported road damage."
        actions={
          <>
            {d?.includes_demo && (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-medium text-amber-900">
                <FlaskConical className="h-3.5 w-3.5" aria-hidden /> Includes demonstration data
              </span>
            )}
            <Switch checked={includeDemo} onChange={setIncludeDemo} label="Include demo data" />
          </>
        }
      />
      <div className="mb-5 flex flex-wrap gap-3">
        <Segmented label="Date range" value={days} onChange={setDays} options={[{ value: 7, label: '7 days' }, { value: 30, label: '30 days' }, { value: 90, label: '90 days' }]} />
        <Segmented label="Granularity" value={gran} onChange={setGran} options={[{ value: 'day', label: 'Per day' }, { value: 'week', label: 'Per week' }]} />
      </div>
      {q.isError ? (
        <ErrorCard error={q.error} onRetry={() => q.refetch()} title="Could not load analytics" />
      ) : q.isLoading || !d ? (
        <div className="grid gap-5 lg:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-64" />)}</div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          <Card title="Reports over time" subtitle={`Last ${days} days, per ${gran}`} className="lg:col-span-2">
            {d.timeline.every((t) => t.count === 0) ? (
              <EmptyState title="No reports in this period">Try a longer range or include demonstration data.</EmptyState>
            ) : (
              <TimelineChart data={d.timeline} weekly={gran === 'week'} height={260} />
            )}
          </Card>
          <Card title="Category distribution" subtitle={`${formatNumber(total)} reports`}>
            {total === 0 ? <EmptyState title="No category data yet" /> : <CategoryBars data={d.categories} />}
          </Card>
          <Card title="Verification status">
            {d.verification.every((v) => v.count === 0) ? <EmptyState title="No reports yet" /> : <StatusBars data={d.verification} />}
          </Card>
          <Card title="Geographic distribution" subtitle="Reports grouped into roughly 1 km cells" className="lg:col-span-2" bodyClassName="p-5">
            {d.geographic.length === 0 ? (
              <EmptyState title="No located reports">Reports with coordinates will appear here.</EmptyState>
            ) : (
              <div className="grid gap-5 lg:grid-cols-5">
                <div className="lg:col-span-3"><BubbleMap cells={d.geographic} center={center} zoom={meta.data?.map.default_zoom ?? 12} /></div>
                <ol className="space-y-1.5 text-sm lg:col-span-2" aria-label="Areas ranked by report count">
                  {ranked.slice(0, 10).map((g, i) => (
                    <li key={i} className="flex items-center gap-2 rounded-lg bg-canvas px-3 py-2">
                      <span className="num w-5 text-xs text-ink-500">{i + 1}</span>
                      <span className="min-w-0 flex-1 truncate" title={g.label}>{g.label || 'Unlabelled area'}</span>
                      <span className="num font-semibold">{g.count}</span>
                    </li>
                  ))}
                </ol>
              </div>
            )}
          </Card>
          <Card title="Confidence distribution" subtitle={`${formatNumber(withConf)} reports with a model confidence (manual reports excluded)`} className="lg:col-span-2">
            {withConf === 0 ? <EmptyState title="No AI confidence values yet" /> : <Histogram data={d.confidence_distribution} />}
          </Card>
        </div>
      )}
    </>
  )
}
