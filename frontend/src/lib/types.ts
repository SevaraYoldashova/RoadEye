export type DamageCategory =
  | 'pothole'
  | 'longitudinal_crack'
  | 'transverse_crack'
  | 'alligator_crack'
  | 'other_damage'
export type VerificationStatus = 'unverified' | 'verified' | 'rejected'
export type ReportSource = 'ai_model' | 'ai_demo' | 'manual' | 'seed_demo'
export type Role = 'user' | 'reviewer' | 'admin'

export interface Bbox {
  x: number
  y: number
  width: number
  height: number
}

export interface Detection {
  id?: number
  category: DamageCategory
  category_label: string
  raw_label: string
  confidence: number
  bbox: Bbox
  is_demo: boolean
}

export interface PublicUser {
  id: number
  display_name: string
}

export interface AuthUser extends PublicUser {
  email: string
  role: Role
}

export interface Report {
  id: number
  code: string
  damage_category: DamageCategory
  category_label: string
  confidence: number | null
  latitude: number
  longitude: number
  location_description: string
  description: string
  verification_status: VerificationStatus
  source: ReportSource
  is_demo: boolean
  image_url: string | null
  annotated_image_url: string | null
  detection_count: number
  created_by: PublicUser | null
  created_at: string
  updated_at: string
}

export interface ReportNote {
  id: number
  body: string
  author: PublicUser | null
  created_at: string
}

export interface ReportDetail extends Report {
  detections: Detection[]
  notes: ReportNote[]
}

export interface Paginated<T> {
  items: T[]
  page: number
  page_size: number
  total: number
  total_pages: number
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  version: string
  time: string
  services: {
    database: { status: string }
    ai: {
      status: 'ok' | 'unavailable'
      mode: 'model' | 'demo' | 'unavailable'
      model_name: string | null
      model_version: string | null
      message?: string | null
    }
  }
}

export interface MetaResponse {
  version: string
  limits: {
    max_upload_bytes: number
    accepted_mime_types: string[]
    default_confidence: number
    min_confidence: number
    max_confidence: number
  }
  map: { default_center: { lat: number; lng: number }; default_zoom: number }
  categories: { key: DamageCategory; label: string }[]
  statuses: { key: VerificationStatus; label: string }[]
  demo: {
    seed_data_enabled: boolean
    demo_credentials: { email: string; password: string } | null
  }
}

export interface LoginResponse {
  token: string
  expires_at: string
  user: AuthUser
}

export interface AnalysisResult {
  analysis_id: string
  mode: 'model' | 'demo'
  is_demo: boolean
  notice: string | null
  disclaimer: string
  model: { name: string; version: string | null; labels: string[] }
  confidence_threshold: number
  processing_ms: number
  image: { url: string; width: number; height: number; size_bytes: number; format: string }
  annotated_image_url: string | null
  detections: Detection[]
  created_at: string
}

export interface DashboardStats {
  includes_demo: boolean
  totals: {
    total_reports: number
    potholes: number
    cracks: number
    verified: number
    demo_reports: number
  }
  over_time: { date: string; count: number }[]
  categories: { category: DamageCategory; label: string; count: number }[]
  locations: { label: string; count: number }[]
}

export interface AnalyticsResponse {
  includes_demo: boolean
  generated_at: string
  categories: { category: DamageCategory; label: string; count: number }[]
  timeline: { date: string; count: number }[]
  verification: { status: VerificationStatus; label: string; count: number }[]
  geographic: { latitude: number; longitude: number; count: number; label: string }[]
  confidence_distribution: { from: number; to: number; count: number }[]
}

export interface ReportQuery {
  search?: string
  category?: string
  status?: string
  include_demo?: boolean
  page?: number
  page_size?: number
  sort?: 'created_at' | 'confidence'
  order?: 'asc' | 'desc'
}

export interface CreateReportBody {
  analysis_id?: string
  damage_category?: DamageCategory
  latitude: number
  longitude: number
  location_description?: string
  description?: string
}
