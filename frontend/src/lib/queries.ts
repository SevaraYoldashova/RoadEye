import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { api } from './api'
import type { ReportQuery } from './types'

export const qk = {
  meta: ['meta'] as const,
  health: ['health'] as const,
  stats: (d: boolean) => ['stats', d] as const,
  analytics: (d: boolean, days: number, g: string) => ['analytics', d, days, g] as const,
  reports: (q: ReportQuery) => ['reports', q] as const,
  report: (id: string) => ['report', id] as const,
}

export function useMeta() {
  return useQuery({ queryKey: qk.meta, queryFn: ({ signal }) => api.meta(signal), staleTime: 5 * 60_000 })
}
export function useHealth() {
  return useQuery({
    queryKey: qk.health,
    queryFn: ({ signal }) => api.health(signal),
    refetchInterval: 30_000,
    staleTime: 15_000,
    retry: 1,
  })
}
export function useStats(includeDemo: boolean) {
  return useQuery({ queryKey: qk.stats(includeDemo), queryFn: ({ signal }) => api.stats(includeDemo, signal) })
}
export function useReports(q: ReportQuery) {
  return useQuery({
    queryKey: qk.reports(q),
    queryFn: ({ signal }) => api.reports(q, signal),
    placeholderData: keepPreviousData,
  })
}
