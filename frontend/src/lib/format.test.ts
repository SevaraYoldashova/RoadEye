import { describe, expect, it } from 'vitest'
import { formatBytes, formatDay, formatElapsed, formatPercent } from './format'
import { buildQuery, parseErrorBody } from './api'

describe('format helpers', () => {
  it('formats percent and null confidence', () => {
    expect(formatPercent(0.8731)).toBe('87%')
    expect(formatPercent(0.8731, 1)).toBe('87.3%')
    expect(formatPercent(null)).toBe('-')
  })
  it('formats bytes', () => {
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(10 * 1024 * 1024)).toBe('10.0 MB')
  })
  it('formats elapsed time', () => {
    expect(formatElapsed(65_000)).toBe('1:05')
  })
  it('formats calendar days without timezone shift', () => {
    expect(formatDay('2026-11-01')).toBe('01 Nov')
  })
})

describe('api helpers', () => {
  it('builds queries, skipping empty values', () => {
    expect(buildQuery({ a: 1, b: '', c: undefined, d: false })).toBe('?a=1&d=false')
    expect(buildQuery({})).toBe('')
  })
  it('parses the error envelope', () => {
    const e = parseErrorBody(400, { error: { code: 'validation_error', message: 'Bad', details: { latitude: 'out of range' } } })
    expect(e.code).toBe('validation_error')
    expect(e.details?.latitude).toBe('out of range')
  })
  it('falls back for non-JSON error bodies', () => {
    expect(parseErrorBody(502, null).code).toBe('ai_error')
    expect(parseErrorBody(503, '<html>').code).toBe('ai_unavailable')
    expect(parseErrorBody(0, null).message).toMatch(/Cannot reach/)
  })
})
