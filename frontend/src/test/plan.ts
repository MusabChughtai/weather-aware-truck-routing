// A small /api/plan response, cut down from docs/samples/plan-denver-slc.json (Denver to Salt Lake City,
// 45,000 lb, departing Sat 19 Dec 2026 06:00 MST). Geometry and most checkpoints are trimmed; the
// summaries, ranking and the checkpoints used in the tests are copied from the sample.
import type { Checkpoint, HeatmapFrame, PlanResponse, Route } from '../api/types'

const DEPARTURE = '2026-12-19T06:00:00-07:00'

const NO_MILES = { LOW: 0, MODERATE: 0, HIGH: 0, SEVERE: 0, NO_TRAVEL: 0 }

export const LOW_CHECKPOINT: Checkpoint = {
  mile: 0,
  lat: 39.73845,
  lon: -104.98486,
  eta: DEPARTURE,
  no_forecast: false,
  forecast_time: DEPARTURE,
  wind_mph: 5.6,
  rain_in_hr: 0,
  snow_in_hr: 0,
  level: 'LOW',
  cause: { condition: 'wind', value: 5.6, unit: 'mph', rule: 'wind <25 mph is Low' },
}

export const SEVERE_CHECKPOINT: Checkpoint = {
  mile: 125,
  lat: 41.12599,
  lon: -105.31655,
  eta: '2026-12-19T07:48:16-07:00',
  no_forecast: false,
  forecast_time: '2026-12-19T08:00:00-07:00',
  wind_mph: 43.1,
  rain_in_hr: 0,
  snow_in_hr: 0,
  level: 'SEVERE',
  cause: { condition: 'wind', value: 43.1, unit: 'mph', rule: 'load rule: wind 35-44 mph with load > 40,000 lb is Severe' },
}

export const NO_FORECAST_CHECKPOINT: Checkpoint = {
  ...LOW_CHECKPOINT,
  mile: 500,
  eta: '2026-12-21T09:30:00-07:00',
  no_forecast: true,
  forecast_time: null,
  wind_mph: null,
  rain_in_hr: null,
  snow_in_hr: null,
  level: null,
  cause: null,
}

function route(id: string, fields: Partial<Route> & Pick<Route, 'distance_miles' | 'duration_s' | 'arrival' | 'summary'>): Route {
  return {
    id,
    name: `Route ${id.slice(-1)}`,
    generated: false,
    departure: DEPARTURE,
    effective_settings: {},
    geometry: [],
    segments: [],
    checkpoints: [LOW_CHECKPOINT],
    ...fields,
  }
}

const ROUTE_1 = route('route-1', {
  distance_miles: 525.6,
  duration_s: 28800,
  arrival: '2026-12-19T14:00:00-07:00',
  summary: { miles_by_level: { ...NO_MILES, LOW: 525.6 }, no_forecast_miles: 0, average_risk: 0, no_travel: false },
})

const ROUTE_2 = route('route-2', {
  distance_miles: 617.1,
  duration_s: 34346,
  arrival: '2026-12-19T15:32:26-07:00',
  summary: {
    miles_by_level: { ...NO_MILES, LOW: 317.1, MODERATE: 200, SEVERE: 100 },
    no_forecast_miles: 0,
    average_risk: 0.81,
    no_travel: false,
  },
  checkpoints: [LOW_CHECKPOINT, SEVERE_CHECKPOINT],
})

const ROUTE_3 = route('route-3', {
  distance_miles: 489.1,
  duration_s: 32052,
  arrival: '2026-12-19T14:54:12-07:00',
  summary: { miles_by_level: { ...NO_MILES, LOW: 489.1 }, no_forecast_miles: 0, average_risk: 0, no_travel: false },
})

/** 49 hourly frames, +0 h to +48 h after departure, as the API sends them. */
export const FRAMES: HeatmapFrame[] = Array.from({ length: 49 }, (_, hour) => ({
  hour,
  time: new Date(Date.parse(DEPARTURE) + hour * 3_600_000).toISOString(),
  scores: [0, 1, null],
}))

export const PLAN: PlanResponse = {
  request: {
    origin: { label: 'Denver, CO', lat: 39.738453, lon: -104.984853 },
    destination: { label: 'Salt Lake City, UT', lat: 40.758478, lon: -111.888142 },
    departure: DEPARTURE,
    timezone: 'America/Denver',
    timezone_abbreviation: 'MST',
    load_lb: 45000,
    interval_miles: 25,
  },
  routes: [ROUTE_1, ROUTE_2, ROUTE_3],
  ranking: {
    order: ['route-1', 'route-3', 'route-2'],
    recommended_id: 'route-1',
    reason: 'Route 1 is recommended because it ties Route 3 on weather risk and is faster (8 h 00 min vs 8 h 54 min).',
  },
  heatmap_grid: [
    [-105, 40],
    [-108, 41],
    [-111, 40.5],
  ],
  heatmap_frames: FRAMES,
}

/** The same trip where every route crosses No Travel conditions (reason worded as the backend words it). */
export function allNoTravelPlan(): PlanResponse {
  const noTravel = (r: Route): Route => ({
    ...r,
    summary: {
      miles_by_level: { ...r.summary.miles_by_level, NO_TRAVEL: 25 },
      no_forecast_miles: 0,
      average_risk: 1.5,
      no_travel: true,
    },
  })
  return {
    ...PLAN,
    routes: PLAN.routes.map(noTravel),
    ranking: {
      ...PLAN.ranking,
      reason:
        'Every route crosses No Travel conditions; Route 1 is the least risky of them, but travel is not advised at this departure time.',
    },
  }
}
