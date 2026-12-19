// Shapes of the Django API (see backend/routing/planner.py).

export type Level = 'LOW' | 'MODERATE' | 'HIGH' | 'SEVERE' | 'NO_TRAVEL'

export type LonLat = [number, number]

export interface Place {
  label: string
  lat: number
  lon: number
}

export interface Cause {
  condition: 'wind' | 'rain' | 'snow'
  value: number
  unit: string
  rule: string
}

export interface Checkpoint {
  mile: number
  lat: number
  lon: number
  eta: string
  no_forecast: boolean
  forecast_time: string | null
  wind_mph: number | null
  rain_in_hr: number | null
  snow_in_hr: number | null
  level: Level | null
  cause: Cause | null
}

export interface Segment {
  start_mile: number
  end_mile: number
  level: Level | null
  start_index: number
  end_index: number
}

export interface RouteSummary {
  miles_by_level: Record<Level, number>
  no_forecast_miles: number
  average_risk: number | null
  no_travel: boolean
}

export interface Route {
  id: string
  name: string
  generated: boolean
  distance_miles: number
  duration_s: number
  departure: string
  arrival: string
  effective_settings: Record<string, string>
  geometry: LonLat[]
  segments: Segment[]
  summary: RouteSummary
  checkpoints: Checkpoint[]
}

export interface HeatmapFrame {
  hour: number
  time: string
  scores: (number | null)[]
}

export interface PlanResponse {
  request: {
    origin: Place
    destination: Place
    departure: string
    timezone: string // IANA zone of the origin; all times are shown in it
    timezone_abbreviation: string
    load_lb: number
    interval_miles: number
  }
  routes: Route[]
  ranking: { order: string[]; recommended_id: string; reason: string }
  heatmap_grid: LonLat[]
  heatmap_frames: HeatmapFrame[]
}

export type Interval = 10 | 25 | 50

export interface PlanInput {
  origin: Place | string
  destination: Place | string
  /** "YYYY-MM-DDTHH:mm" local time at the origin (no offset). */
  departure: string
  load_lb: number
  interval_miles: Interval
}
