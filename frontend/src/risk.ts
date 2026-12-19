import type { Level } from './api/types'

type RGB = [number, number, number]

export const LEVELS: Level[] = ['LOW', 'MODERATE', 'HIGH', 'SEVERE', 'NO_TRAVEL']

export const LEVEL_LABELS: Record<Level, string> = {
  LOW: 'Low',
  MODERATE: 'Moderate',
  HIGH: 'High',
  SEVERE: 'Severe',
  NO_TRAVEL: 'No Travel',
}

export const LEVEL_RGB: Record<Level, RGB> = {
  LOW: [46, 125, 50],
  MODERATE: [249, 168, 37],
  HIGH: [239, 108, 0],
  SEVERE: [198, 40, 40],
  NO_TRAVEL: [106, 27, 154],
}

export const NO_FORECAST_RGB: RGB = [144, 144, 144]
export const NO_FORECAST_LABEL = 'No forecast'

export function levelRgb(level: Level | null): RGB {
  return level ? LEVEL_RGB[level] : NO_FORECAST_RGB
}

export function levelCss(level: Level | null): string {
  return `rgb(${levelRgb(level).join(',')})`
}

// Route number badges: the recommended route uses the theme's primary colour.
export const ROUTE_BADGE_RGB = { recommended: [13, 92, 117] as RGB, other: [69, 79, 91] as RGB }

export function routeBadgeCss(recommended: boolean): string {
  return `rgb(${(recommended ? ROUTE_BADGE_RGB.recommended : ROUTE_BADGE_RGB.other).join(',')})`
}
