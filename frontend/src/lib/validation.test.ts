import { describe, expect, it } from 'vitest'
import { analysisErrorMessage, bboxToStyle, clamp, parseCoord, validateImageFile } from './validation'
import { formatBytes, formatDay, formatElapsed, formatPercent } from './format'
import { parseErrorBody } from './api'
import { buildQuery } from './api'

const limits = { max_upload_bytes: 10 * 1024 * 1024, accepted_mime_types: ['image/jpeg', 'image/png', 'image/webp'] }

describe('validateImageFile', () => {
  it('accepts a jpeg under the limit', () => {
    expect(validateImageFile({ type: 'image/jpeg', size: 1000 }, limits)).toBeNull()
  })
  it('rejects unsupported type', () => {
    expect(validateImageFile({ type: 'image/gif', size: 1000 }, limits)).toMatch(/Unsupported/)
  })
  it('rejects oversize and empty', () => {
    expect(validateImageFile({ type: 'image/png', size: limits.max_upload_bytes + 1 }, limits)).toMatch(/maximum/)
    expect(validateImageFile({ type: 'image/png', size: 0 }, limits)).toMatch(/empty/)
  })
})

describe('bboxToStyle', () => {
  it('converts normalised boxes to percentages', () => {
    expect(bboxToStyle({ x: 0.25, y: 0.5, width: 0.1, height: 0.2 })).toEqual({
      left: '25%', top: '50%', width: '10%', height: '20%',
    })
  })
  it('clamps boxes that overflow the image', () => {
    const s = bboxToStyle({ x: 0.9, y: -0.1, width: 0.5, height: 2 })
    expect(parseFloat(s.width)).toBeCloseTo(10)
    expect(s.top).toBe('0%')
    expect(s.height).toBe('100%')
  })
})

describe('parseCoord', () => {
  it('parses and bounds', () => {
    expect(parseCoord('37.96', 'lat')).toBe(37.96)
    expect(parseCoord('37,96', 'lat')).toBe(37.96)
    expect(parseCoord('91', 'lat')).toBeNull()
    expect(parseCoord('181', 'lng')).toBeNull()
    expect(parseCoord('', 'lng')).toBeNull()
    expect(parseCoord('abc', 'lng')).toBeNull()
  })
})

describe('formatters', () => {
  it('formats', () => {
    expect(formatPercent(0.8731)).toBe('87%')
    expect(formatPercent(null)).toBe('-')
    expect(formatBytes(10485760)).toBe('10.0 MB')
    expect(formatDay('2026-11-01')).toBe('01 Nov')
    expect(formatElapsed(65000)).toBe('1:05')
    expect(clamp(5, 0, 1)).toBe(1)
  })
})

describe('error parsing', () => {
  it('parses the contract envelope', () => {
    const e = parseErrorBody(400, { error: { code: 'validation_error', message: 'bad', details: { latitude: 'out of range' } } })
    expect(e.code).toBe('validation_error')
    expect(e.details).toEqual({ latitude: 'out of range' })
  })
  it('falls back on non-JSON bodies', () => {
    expect(parseErrorBody(413, null).code).toBe('payload_too_large')
    expect(parseErrorBody(502, 'x').code).toBe('ai_error')
  })
  it('maps analysis errors', () => {
    expect(analysisErrorMessage({ status: 503, code: 'ai_unavailable', message: '' }).retry).toBe(true)
    expect(analysisErrorMessage({ status: 413, code: 'payload_too_large', message: '' }).retry).toBe(false)
  })
})

describe('buildQuery', () => {
  it('skips empty values', () => {
    expect(buildQuery({ a: 1, b: '', c: undefined, d: false })).toBe('?a=1&d=false')
    expect(buildQuery({})).toBe('')
  })
})
