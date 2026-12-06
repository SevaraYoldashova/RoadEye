import { describe, expect, it } from 'vitest'
import { DEFAULT_FILTERS, filtersToParams, filtersToQuery, parseFilters } from './reportParams'

describe('report filter URL sync', () => {
  it('parses defaults from empty params', () => {
    expect(parseFilters(new URLSearchParams())).toEqual(DEFAULT_FILTERS)
  })
  it('rejects unknown enum values and bad pages', () => {
    const f = parseFilters(new URLSearchParams('category=bogus&status=nope&page=-3&sort=x&order=up'))
    expect(f.category).toBe('')
    expect(f.status).toBe('')
    expect(f.page).toBe(1)
    expect(f.sort).toBe('created_at')
    expect(f.order).toBe('desc')
  })
  it('round-trips non-default values and omits defaults', () => {
    const f = parseFilters(
      new URLSearchParams('search=RE-12&category=pothole&status=verified&include_demo=false&sort=confidence&order=asc&page=3'),
    )
    expect(f.includeDemo).toBe(false)
    expect(f.page).toBe(3)
    const sp = filtersToParams(f)
    expect(sp.get('sort')).toBe('confidence')
    expect(filtersToParams(DEFAULT_FILTERS).toString()).toBe('')
  })
  it('falls back to the default include-demo setting when unspecified', () => {
    expect(filtersToQuery(DEFAULT_FILTERS, false, 20).include_demo).toBe(false)
    expect(filtersToQuery({ ...DEFAULT_FILTERS, includeDemo: true }, false, 20).include_demo).toBe(true)
  })
})
