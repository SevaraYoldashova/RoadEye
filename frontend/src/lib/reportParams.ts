import type { ReportQuery } from './types'
import { CATEGORY_ORDER, STATUS_ORDER } from './categories'

export type SortKey = 'created_at' | 'confidence'
export type SortOrder = 'asc' | 'desc'

export interface ReportFilters {
  search: string
  category: string
  status: string
  /** null = not specified in the URL, fall back to the user's default setting */
  includeDemo: boolean | null
  sort: SortKey
  order: SortOrder
  page: number
}

export const DEFAULT_FILTERS: ReportFilters = {
  search: '',
  category: '',
  status: '',
  includeDemo: null,
  sort: 'created_at',
  order: 'desc',
  page: 1,
}

export function parseFilters(sp: URLSearchParams): ReportFilters {
  const category = sp.get('category') ?? ''
  const status = sp.get('status') ?? ''
  const demo = sp.get('include_demo')
  const pageN = Number(sp.get('page'))
  return {
    search: sp.get('search') ?? '',
    category: (CATEGORY_ORDER as string[]).includes(category) ? category : '',
    status: (STATUS_ORDER as string[]).includes(status) ? status : '',
    includeDemo: demo === 'true' ? true : demo === 'false' ? false : null,
    sort: sp.get('sort') === 'confidence' ? 'confidence' : 'created_at',
    order: sp.get('order') === 'asc' ? 'asc' : 'desc',
    page: Number.isInteger(pageN) && pageN >= 1 ? pageN : 1,
  }
}

/** Serialise only non-default values so URLs stay short and shareable. */
export function filtersToParams(f: ReportFilters): URLSearchParams {
  const sp = new URLSearchParams()
  if (f.search.trim()) sp.set('search', f.search.trim())
  if (f.category) sp.set('category', f.category)
  if (f.status) sp.set('status', f.status)
  if (f.includeDemo !== null) sp.set('include_demo', String(f.includeDemo))
  if (f.sort !== 'created_at') sp.set('sort', f.sort)
  if (f.order !== 'desc') sp.set('order', f.order)
  if (f.page > 1) sp.set('page', String(f.page))
  return sp
}

export function filtersToQuery(f: ReportFilters, defaultIncludeDemo: boolean, pageSize: number): ReportQuery {
  return {
    search: f.search.trim() || undefined,
    category: f.category || undefined,
    status: f.status || undefined,
    include_demo: f.includeDemo ?? defaultIncludeDemo,
    page: f.page,
    page_size: pageSize,
    sort: f.sort,
    order: f.order,
  }
}
