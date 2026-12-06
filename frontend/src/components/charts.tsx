import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Area, AreaChart } from 'recharts'
import { CATEGORY_COLOR, STATUS_COLOR, categoryColor } from '../lib/categories'
import { formatDay, formatNumber } from '../lib/format'
import type { VerificationStatus } from '../lib/types'

const AXIS = { fontSize: 11, fill: '#5B6B7F' }
const GRID = '#E3E8EF'

function TipBox({ title, rows }: { title: string; rows: { label: string; value: string; color?: string }[] }) {
  return (
    <div className="rounded-lg border border-line bg-white px-3 py-2 text-xs shadow-pop">
      <p className="mb-1 font-semibold text-ink">{title}</p>
      {rows.map((r) => (
        <p key={r.label} className="flex items-center gap-1.5 text-ink-500">
          {r.color && <span className="h-2 w-2 rounded-full" style={{ backgroundColor: r.color }} aria-hidden />}
          {r.label}: <span className="num font-semibold text-ink">{r.value}</span>
        </p>
      ))}
    </div>
  )
}

export function TimelineChart({
  data,
  weekly = false,
  height = 240,
  label = 'Reports over time',
}: {
  data: { date: string; count: number }[]
  weekly?: boolean
  height?: number
  label?: string
}) {
  return (
    <div style={{ height }} role="img" aria-label={`${label}: ${data.reduce((s, d) => s + d.count, 0)} reports in ${data.length} ${weekly ? 'weeks' : 'days'}`}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <defs>
            <linearGradient id="tl-fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#0F766E" stopOpacity={0.18} />
              <stop offset="100%" stopColor="#0F766E" stopOpacity={0.02} />
            </linearGradient>
          </defs>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey="date" tickFormatter={formatDay} tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} minTickGap={24} />
          <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} width={40} />
          <Tooltip
            cursor={{ stroke: '#A3AFBF' }}
            content={({ active, payload }) =>
              active && payload && payload.length ? (
                <TipBox
                  title={`${weekly ? 'Week of ' : ''}${formatDay(String(payload[0].payload.date))}`}
                  rows={[{ label: 'Reports', value: formatNumber(Number(payload[0].value)), color: '#0F766E' }]}
                />
              ) : null
            }
          />
          <Area type="monotone" dataKey="count" stroke="#0F766E" strokeWidth={2} fill="url(#tl-fill)" isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

export function CategoryDonut({ data }: { data: { category: string; label: string; count: number }[] }) {
  const total = data.reduce((s, d) => s + d.count, 0)
  const live = data.filter((d) => d.count > 0)
  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center">
      <div className="relative h-44 w-44 shrink-0" role="img" aria-label={`Category distribution of ${total} reports`}>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie data={live} dataKey="count" nameKey="label" innerRadius={52} outerRadius={78} paddingAngle={live.length > 1 ? 2 : 0} stroke="none" isAnimationActive={false}>
              {live.map((d) => (
                <Cell key={d.category} fill={categoryColor(d.category)} />
              ))}
            </Pie>
            <Tooltip
              content={({ active, payload }) =>
                active && payload && payload.length ? (
                  <TipBox
                    title={String(payload[0].name)}
                    rows={[{ label: 'Reports', value: `${formatNumber(Number(payload[0].value))} (${Math.round((Number(payload[0].value) / total) * 100)}%)` }]}
                  />
                ) : null
              }
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          <span className="num text-2xl font-semibold">{formatNumber(total)}</span>
          <span className="text-2xs text-ink-500">reports</span>
        </div>
      </div>
      <ul className="w-full min-w-0 flex-1 space-y-1.5">
        {data.map((d) => (
          <li key={d.category} className="flex items-center justify-between gap-3 text-sm">
            <span className="flex min-w-0 items-center gap-2">
              <span className="h-2.5 w-2.5 shrink-0 rounded-sm" style={{ backgroundColor: categoryColor(d.category) }} aria-hidden />
              <span className="truncate">{d.label}</span>
            </span>
            <span className="num shrink-0 text-ink-500">
              <span className="font-semibold text-ink">{formatNumber(d.count)}</span>
              {total > 0 && <span className="ml-1.5 inline-block w-9 text-right text-xs">{Math.round((d.count / total) * 100)}%</span>}
            </span>
          </li>
        ))}
      </ul>
    </div>
  )
}

export function HBarChart({ data, color = '#0F766E' }: { data: { label: string; count: number }[]; color?: string }) {
  const height = Math.max(120, data.length * 34 + 16)
  return (
    <div style={{ height }} role="img" aria-label={`Bar chart of ${data.length} locations`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 0, right: 24, left: 0, bottom: 0 }}>
          <CartesianGrid stroke={GRID} horizontal={false} />
          <XAxis type="number" allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} />
          <YAxis
            type="category"
            dataKey="label"
            width={140}
            tick={AXIS}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v: string) => (v.length > 22 ? `${v.slice(0, 21)}…` : v)}
          />
          <Tooltip
            cursor={{ fill: '#F5F7FA' }}
            content={({ active, payload }) =>
              active && payload && payload.length ? (
                <TipBox title={String(payload[0].payload.label)} rows={[{ label: 'Reports', value: formatNumber(Number(payload[0].value)) }]} />
              ) : null
            }
          />
          <Bar dataKey="count" fill={color} radius={[0, 4, 4, 0]} barSize={16} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function CategoryBars({ data }: { data: { category: string; label: string; count: number }[] }) {
  return (
    <div style={{ height: 240 }} role="img" aria-label="Reports by damage category">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} margin={{ top: 8, right: 8, left: -12, bottom: 0 }}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} interval={0} tickFormatter={(v: string) => v.replace(' Crack', '').replace('Other Road Damage', 'Other')} />
          <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} width={40} />
          <Tooltip
            cursor={{ fill: '#F5F7FA' }}
            content={({ active, payload }) =>
              active && payload && payload.length ? (
                <TipBox title={String(payload[0].payload.label)} rows={[{ label: 'Reports', value: formatNumber(Number(payload[0].value)) }]} />
              ) : null
            }
          />
          <Bar dataKey="count" radius={[4, 4, 0, 0]} maxBarSize={48} isAnimationActive={false}>
            {data.map((d) => (
              <Cell key={d.category} fill={CATEGORY_COLOR[d.category as keyof typeof CATEGORY_COLOR] ?? '#475569'} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

export function StatusBars({ data }: { data: { status: VerificationStatus; label: string; count: number }[] }) {
  const total = data.reduce((s, d) => s + d.count, 0)
  return (
    <ul className="space-y-4">
      {data.map((d) => (
        <li key={d.status}>
          <div className="mb-1 flex items-baseline justify-between text-sm">
            <span>{d.label}</span>
            <span className="num text-ink-500">
              <span className="font-semibold text-ink">{formatNumber(d.count)}</span>
              {total > 0 && <span className="ml-1.5 text-xs">{Math.round((d.count / total) * 100)}%</span>}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-line" role="presentation">
            <div className="h-full rounded-full" style={{ width: `${total ? (d.count / total) * 100 : 0}%`, backgroundColor: STATUS_COLOR[d.status] }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function Histogram({ data }: { data: { from: number; to: number; count: number }[] }) {
  const rows = data.map((d) => ({ ...d, label: `${Math.round(d.from * 100)}-${Math.round(d.to * 100)}%` }))
  return (
    <div style={{ height: 220 }} role="img" aria-label="Distribution of model confidence values">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={rows} margin={{ top: 8, right: 8, left: -12, bottom: 0 }} barCategoryGap={2}>
          <CartesianGrid stroke={GRID} vertical={false} />
          <XAxis dataKey="label" tick={AXIS} tickLine={false} axisLine={{ stroke: GRID }} interval={0} />
          <YAxis allowDecimals={false} tick={AXIS} tickLine={false} axisLine={false} width={40} />
          <Tooltip
            cursor={{ fill: '#F5F7FA' }}
            content={({ active, payload }) =>
              active && payload && payload.length ? (
                <TipBox title={`Confidence ${String(payload[0].payload.label)}`} rows={[{ label: 'Reports', value: formatNumber(Number(payload[0].value)) }]} />
              ) : null
            }
          />
          <Bar dataKey="count" fill="#0F766E" radius={[3, 3, 0, 0]} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
