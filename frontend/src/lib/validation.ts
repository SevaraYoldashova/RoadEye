import type { Bbox } from './types'
import { formatBytes } from './format'

export interface UploadLimits {
  max_upload_bytes: number
  accepted_mime_types: string[]
}

/** Returns an error message, or null when the file is acceptable. */
export function validateImageFile(
  file: { type: string; size: number; name?: string },
  limits: UploadLimits,
): string | null {
  if (!limits.accepted_mime_types.includes(file.type)) {
    const accepted = limits.accepted_mime_types.map((m) => m.replace('image/', '').toUpperCase()).join(', ')
    return `Unsupported file type. Please upload an image (${accepted}).`
  }
  if (file.size <= 0) return 'The selected file is empty.'
  if (file.size > limits.max_upload_bytes) {
    return `This image is ${formatBytes(file.size)}. The maximum size is ${formatBytes(limits.max_upload_bytes)}.`
  }
  return null
}

export function clamp(n: number, min: number, max: number): number {
  return Math.min(max, Math.max(min, n))
}

/** Convert a normalised bbox to CSS percentage strings for overlay positioning. */
export function bboxToStyle(b: Bbox): { left: string; top: string; width: string; height: string } {
  const x = clamp(b.x, 0, 1)
  const y = clamp(b.y, 0, 1)
  const w = clamp(b.width, 0, 1 - x)
  const h = clamp(b.height, 0, 1 - y)
  return { left: `${x * 100}%`, top: `${y * 100}%`, width: `${w * 100}%`, height: `${h * 100}%` }
}

export function parseCoord(value: string, kind: 'lat' | 'lng'): number | null {
  const t = value.trim().replace(',', '.')
  if (t === '') return null
  const n = Number(t)
  if (!Number.isFinite(n)) return null
  const lim = kind === 'lat' ? 90 : 180
  return n < -lim || n > lim ? null : n
}

export interface ErrorLike {
  status: number
  code: string
  message: string
}

/** Friendly, actionable message for analysis failures, mapped from contract codes. */
export function analysisErrorMessage(e: ErrorLike): { title: string; body: string; retry: boolean } {
  switch (e.code) {
    case 'payload_too_large':
      return { title: 'Image too large', body: 'The server rejected this file because it exceeds the upload limit. Choose a smaller image.', retry: false }
    case 'unsupported_media_type':
      return { title: 'Unsupported image type', body: 'Only JPEG, PNG and WebP images can be analysed.', retry: false }
    case 'invalid_image':
      return { title: 'Image could not be read', body: e.message || 'The file is not a valid image. Try a different photo.', retry: false }
    case 'ai_unavailable':
      return { title: 'AI service unavailable', body: 'The detection model is not reachable right now. Your image was not analysed. Try again in a moment.', retry: true }
    case 'ai_error':
      return { title: 'The AI service returned an error', body: 'Analysis failed on the server. You can retry, or try a different image.', retry: true }
    case 'unauthorized':
      return { title: 'Sign in required', body: 'Your session has expired. Sign in again to run an analysis.', retry: false }
    case 'network_error':
      return { title: 'Connection problem', body: e.message, retry: true }
    default:
      return { title: 'Analysis failed', body: e.message || 'Something went wrong.', retry: true }
  }
}
