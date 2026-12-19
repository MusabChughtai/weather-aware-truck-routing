import { describe, expect, it } from 'vitest'
import { LEVEL_LABELS, LEVELS, levelCss } from './risk'

describe('risk levels', () => {
  it('orders the five levels from Low to No Travel', () => {
    expect(LEVELS.map((level) => LEVEL_LABELS[level])).toEqual(['Low', 'Moderate', 'High', 'Severe', 'No Travel'])
  })

  it('gives each level its own colour and grey for no forecast', () => {
    const colours = [...LEVELS.map((level) => levelCss(level)), levelCss(null)]
    expect(new Set(colours).size).toBe(6)
    expect(levelCss('LOW')).toBe('rgb(46,125,50)')
    expect(levelCss(null)).toBe('rgb(144,144,144)')
  })
})
