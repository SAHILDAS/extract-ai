import { describe, expect, it } from 'vitest'
import { evidenceParts, percent, show } from './api'

describe('formatting extraction results', () => {
  it('keeps false, zero, and null distinct', () => {
    expect(show(false)).toBe('false')
    expect(show(0)).toBe('0')
    expect(show(null)).toBe('—')
  })
  it('uses Unicode code points for backend source offsets', () => {
    expect(evidenceParts('😀 Total: ₹5', 9, 11)).toEqual(['😀 Total: ', '₹5', ''])
    expect(evidenceParts('short', 0, 9)).toBeNull()
  })
  it('labels unavailable evaluation metrics', () => {
    expect(percent(null)).toBe('—')
    expect(percent(0)).toBe('0.0%')
  })
})
