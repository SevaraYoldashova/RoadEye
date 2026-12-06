import type {
  AnalysisResult,
  AnalyticsResponse,
  AuthUser,
  CreateReportBody,
  DashboardStats,
  HealthResponse,
  LoginResponse,
  MetaResponse,
  Paginated,
  Report,
  ReportDetail,
  ReportNote,
  ReportQuery,
  VerificationStatus,
} from './types'

const BASE = '/api/v1'
const TOKEN_KEY = 'roadeye.token'

export interface ErrorEnvelope {
  error: { code: string; message: string; details?: Record<string, string> }
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details?: Record<string, string>
  constructor(status: number, code: string, message: string, details?: Record<string, string>) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

/* ---- token storage (wrapped: storage may be unavailable) ---- */
export function getToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}
export function setToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* ignore */
  }
}

type UnauthorizedHandler = () => void
let onUnauthorized: UnauthorizedHandler | null = null
export function setUnauthorizedHandler(fn: UnauthorizedHandler | null): void {
  onUnauthorized = fn
}

function isRecord(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null
}

/** Parse the contract error envelope; tolerate non-JSON bodies (e.g. proxy errors). */
export function parseErrorBody(status: number, body: unknown): ApiError {
  if (isRecord(body) && isRecord(body.error)) {
    const e = body.error
    const code = typeof e.code === 'string' ? e.code : fallbackCode(status)
    const message = typeof e.message === 'string' ? e.message : defaultMessage(status)
    let details: Record<string, string> | undefined
    if (isRecord(e.details)) {
      details = {}
      for (const [k, v] of Object.entries(e.details)) details[k] = String(v)
    }
    return new ApiError(status, code, message, details)
  }
  return new ApiError(status, fallbackCode(status), defaultMessage(status))
}

function fallbackCode(status: number): string {
  switch (status) {
    case 400:
    case 422:
      return 'validation_error'
    case 401:
      return 'unauthorized'
    case 403:
      return 'forbidden'
    case 404:
      return 'not_found'
    case 409:
      return 'conflict'
    case 413:
      return 'payload_too_large'
    case 415:
      return 'unsupported_media_type'
    case 502:
      return 'ai_error'
    case 503:
      return 'ai_unavailable'
    default:
      return 'internal_error'
  }
}

function defaultMessage(status: number): string {
  if (status === 0) return 'Cannot reach the RoadEye server. Check your connection and try again.'
  if (status >= 500) return 'The server reported an error. Please try again shortly.'
  return `Request failed (${status}).`
}

interface RequestOptions {
  method?: string
  body?: unknown
  form?: FormData
  signal?: AbortSignal
  /** Do not trigger the global 401 handler (e.g. login form). */
  skipAuthHandler?: boolean
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  let body: BodyInit | undefined
  if (opts.form) body = opts.form
  else if (opts.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(opts.body)
  }
  let res: Response
  try {
    res = await fetch(BASE + path, { method: opts.method ?? 'GET', headers, body, signal: opts.signal })
  } catch (e) {
    if (e instanceof DOMException && e.name === 'AbortError') throw e
    throw new ApiError(0, 'network_error', defaultMessage(0))
  }
  if (res.status === 204) return undefined as T
  let data: unknown = null
  const text = await res.text()
  if (text) {
    try {
      data = JSON.parse(text)
    } catch {
      data = null
    }
  }
  if (!res.ok) {
    const err = parseErrorBody(res.status, data)
    if (res.status === 401 && !opts.skipAuthHandler && token) {
      setToken(null)
      onUnauthorized?.()
    }
    throw err
  }
  return data as T
}

export function buildQuery(params: Record<string, string | number | boolean | undefined | null>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v === undefined || v === null || v === '') continue
    sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

export const api = {
  health: (signal?: AbortSignal) => request<HealthResponse>('/health', { signal }),
  meta: (signal?: AbortSignal) => request<MetaResponse>('/meta', { signal }),
  login: (email: string, password: string) =>
    request<LoginResponse>('/auth/login', { method: 'POST', body: { email, password }, skipAuthHandler: true }),
  me: () => request<AuthUser>('/auth/me'),
  analyze: (image: File, confidence: number, signal?: AbortSignal) => {
    const form = new FormData()
    form.append('image', image)
    form.append('confidence', String(confidence))
    return request<AnalysisResult>('/detections/analyze', { method: 'POST', form, signal })
  },
  reports: (q: ReportQuery, signal?: AbortSignal) =>
    request<Paginated<Report>>(
      '/reports' +
        buildQuery({
          search: q.search,
          category: q.category,
          status: q.status,
          include_demo: q.include_demo,
          page: q.page,
          page_size: q.page_size,
          sort: q.sort,
          order: q.order,
        }),
      { signal },
    ),
  report: (id: string | number) => request<ReportDetail>(`/reports/${id}`),
  createReport: (body: CreateReportBody) => request<ReportDetail>('/reports', { method: 'POST', body }),
  updateStatus: (id: number, status: VerificationStatus, note?: string) =>
    request<ReportDetail>(`/reports/${id}/status`, { method: 'PATCH', body: { status, note: note || undefined } }),
  addNote: (id: number, body: string) =>
    request<ReportNote>(`/reports/${id}/notes`, { method: 'POST', body: { body } }),
  deleteReport: (id: number) => request<void>(`/reports/${id}`, { method: 'DELETE' }),
  stats: (includeDemo: boolean, signal?: AbortSignal) =>
    request<DashboardStats>(`/dashboard/stats${buildQuery({ include_demo: includeDemo })}`, { signal }),
  analytics: (includeDemo: boolean, days: number, granularity: 'day' | 'week', signal?: AbortSignal) =>
    request<AnalyticsResponse>(
      `/analytics${buildQuery({ include_demo: includeDemo, days, granularity })}`,
      { signal },
    ),
}
