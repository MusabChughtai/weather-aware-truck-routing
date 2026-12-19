import { describe, expect, it } from 'vitest'
import { formatDateTime, formatDuration, formatMiles, zoneAbbreviation, zonedInputValue } from './format'

describe('formatDuration', () => {
  it('shows hours and zero-padded minutes', () => {
    expect(formatDuration(28800)).toBe('8 h 00 min')
    expect(formatDuration(34346)).toBe('9 h 32 min') // rounded to the nearest minute
  })

  it('shows only minutes under an hour', () => {
    expect(formatDuration(1800)).toBe('30 min')
    expect(formatDuration(0)).toBe('0 min')
  })
})

describe('formatMiles', () => {
  it('rounds to one decimal and groups thousands', () => {
    expect(formatMiles(525.6)).toBe('525.6 mi')
    expect(formatMiles(200)).toBe('200 mi')
    expect(formatMiles(1006.34)).toBe('1,006.3 mi')
  })
})

describe('formatDateTime', () => {
  it("shows weekday, time and zone abbreviation in the origin's time zone", () => {
    expect(formatDateTime('2026-12-19T06:00:00-07:00', 'America/Denver')).toBe('Sat, 6:00 am MST')
    expect(formatDateTime('2026-12-19T15:32:26-07:00', 'America/Denver')).toBe('Sat, 3:32 pm MST')
  })

  it('uses the given zone, not the browser zone', () => {
    expect(formatDateTime('2026-12-19T13:00:00Z', 'America/New_York')).toBe('Sat, 8:00 am EST')
    expect(formatDateTime('2026-07-04T18:00:00Z', 'America/Denver')).toBe('Sat, 12:00 pm MDT')
  })
})

describe('zoneAbbreviation', () => {
  it('follows daylight saving time', () => {
    expect(zoneAbbreviation('America/Denver', new Date('2026-12-19T12:00:00Z'))).toBe('MST')
    expect(zoneAbbreviation('America/Denver', new Date('2026-07-04T12:00:00Z'))).toBe('MDT')
  })
})

describe('zonedInputValue', () => {
  it("gives the wall-clock time in the zone as a datetime-local value", () => {
    expect(zonedInputValue(new Date('2026-12-19T13:00:00Z'), 'America/Denver')).toBe('2026-12-19T06:00')
    expect(zonedInputValue(new Date('2026-12-20T04:30:00Z'), 'America/Denver')).toBe('2026-12-19T21:30')
  })
})
