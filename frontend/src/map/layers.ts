import { HeatmapLayer } from '@deck.gl/aggregation-layers'
import type { Color, Layer } from '@deck.gl/core'
import { PathLayer, ScatterplotLayer, TextLayer } from '@deck.gl/layers'
import type { Checkpoint, LonLat, PlanResponse } from '../api/types'
import { LEVEL_RGB, ROUTE_BADGE_RGB, levelRgb } from '../risk'

export interface SegmentDatum {
  routeId: string
  routeName: string
  path: LonLat[]
  color: [number, number, number]
  recommended: boolean
}

export interface CheckpointDatum {
  routeId: string
  routeName: string
  recommended: boolean
  checkpoint: Checkpoint
}

interface LabelDatum {
  routeId: string
  number: string
  position: LonLat
  recommended: boolean
}

export interface RouteData {
  segments: SegmentDatum[]
  checkpoints: CheckpointDatum[]
  labels: LabelDatum[]
}

// Where along each route its number label sits, staggered so labels on shared roads do not overlap.
const LABEL_FRACTIONS = [0.5, 0.33, 0.67, 0.42, 0.58]

/** Point at `fraction` of a path's length (flat approximation; only used to place labels). */
function pointAlong(path: LonLat[], fraction: number): LonLat {
  const lengths = path.slice(1).map((p, i) => Math.hypot(p[0] - path[i][0], p[1] - path[i][1]))
  let remaining = lengths.reduce((sum, l) => sum + l, 0) * fraction
  for (let i = 0; i < lengths.length; i++) {
    if (remaining <= lengths[i]) {
      const t = lengths[i] ? remaining / lengths[i] : 0
      return [path[i][0] + (path[i + 1][0] - path[i][0]) * t, path[i][1] + (path[i + 1][1] - path[i][1]) * t]
    }
    remaining -= lengths[i]
  }
  return path[path.length - 1]
}

/** Flatten a plan into layer data once; highlighting and the heatmap slider reuse it. */
export function buildRouteData(plan: PlanResponse): RouteData {
  const recommendedId = plan.ranking.recommended_id
  const data: RouteData = { segments: [], checkpoints: [], labels: [] }
  plan.routes.forEach((route, index) => {
    const recommended = route.id === recommendedId
    for (const segment of route.segments) {
      data.segments.push({
        routeId: route.id,
        routeName: route.name,
        path: route.geometry.slice(segment.start_index, segment.end_index + 1),
        color: levelRgb(segment.level),
        recommended,
      })
    }
    for (const checkpoint of route.checkpoints) {
      data.checkpoints.push({ routeId: route.id, routeName: route.name, recommended, checkpoint })
    }
    data.labels.push({
      routeId: route.id,
      number: String(index + 1),
      position: pointAlong(route.geometry, LABEL_FRACTIONS[index % LABEL_FRACTIONS.length]),
      recommended,
    })
  })
  // Draw the recommended route last so it sits on top where routes share roads.
  const order = (d: { recommended: boolean }) => Number(d.recommended)
  data.segments.sort((a, b) => order(a) - order(b))
  data.checkpoints.sort((a, b) => order(a) - order(b))
  return data
}

function routeLineLayers(id: string, segments: SegmentDatum[], opacity: number, emphasis: boolean): Layer[] {
  const width = (d: SegmentDatum) => (emphasis ? 8 : d.recommended ? 7 : 4)
  return [
    new PathLayer<SegmentDatum>({
      id: `${id}-casing`,
      data: segments,
      getPath: (d) => d.path,
      getColor: [255, 255, 255],
      getWidth: (d) => width(d) + 4,
      widthUnits: 'pixels',
      capRounded: true,
      jointRounded: true,
      pickable: true, // the white casing widens the click target
      opacity,
    }),
    new PathLayer<SegmentDatum>({
      id: `${id}-segments`,
      data: segments,
      getPath: (d) => d.path,
      getColor: (d) => [...d.color, d.recommended || emphasis ? 255 : 190],
      getWidth: width,
      widthUnits: 'pixels',
      capRounded: true,
      jointRounded: true,
      opacity,
    }),
  ]
}

function checkpointLayer(id: string, checkpoints: CheckpointDatum[], opacity: number, pickable: boolean): Layer {
  return new ScatterplotLayer<CheckpointDatum>({
    id,
    data: checkpoints,
    getPosition: (d) => [d.checkpoint.lon, d.checkpoint.lat],
    getFillColor: (d) => levelRgb(d.checkpoint.level),
    getLineColor: [255, 255, 255],
    getRadius: (d) => (d.recommended ? 6 : 4.5),
    radiusUnits: 'pixels',
    stroked: true,
    lineWidthUnits: 'pixels',
    getLineWidth: 1.5,
    pickable,
    // Brighten the dot under the mouse (done on the GPU, no data update).
    autoHighlight: pickable,
    highlightColor: [255, 255, 255, 120],
    opacity,
  })
}

const DIMMED_OPACITY = 0.25

/**
 * Route, checkpoint and label layers. With a highlighted route, the others are dimmed
 * (a layer opacity change, no data upload) and the highlighted one is redrawn on top.
 * The heatmap slider never touches these layers.
 */
export function buildRouteLayers(data: RouteData, highlightId: string | null): Layer[] {
  const dimmed = highlightId !== null
  const layers = [
    ...routeLineLayers('routes', data.segments, dimmed ? DIMMED_OPACITY : 1, false),
    checkpointLayer('checkpoints', data.checkpoints, dimmed ? DIMMED_OPACITY : 1, !dimmed),
  ]
  if (highlightId) {
    layers.push(
      ...routeLineLayers('highlight', data.segments.filter((d) => d.routeId === highlightId), 1, true),
      checkpointLayer('highlight-checkpoints', data.checkpoints.filter((d) => d.routeId === highlightId), 1, true),
    )
  }
  layers.push(
    new ScatterplotLayer<LabelDatum>({
      id: 'route-label-badges',
      data: data.labels,
      getPosition: (d) => d.position,
      getFillColor: (d) => (d.recommended ? ROUTE_BADGE_RGB.recommended : ROUTE_BADGE_RGB.other),
      getLineColor: [255, 255, 255],
      getRadius: 11,
      radiusUnits: 'pixels',
      stroked: true,
      lineWidthUnits: 'pixels',
      getLineWidth: 2,
    }),
    new TextLayer<LabelDatum>({
      id: 'route-label-numbers',
      data: data.labels,
      getPosition: (d) => d.position,
      getText: (d) => d.number,
      getColor: [255, 255, 255],
      getSize: 13,
      fontWeight: 700,
      fontFamily: 'Roboto, Arial, sans-serif',
      characterSet: '0123456789',
      getTextAnchor: 'middle',
      getAlignmentBaseline: 'center',
    }),
  )
  return layers
}

/** Binary attribute data for one heatmap frame: positions and risk scores of grid points with a forecast. */
export interface HeatmapFrameData {
  length: number
  attributes: {
    getPosition: { value: Float32Array; size: 2 }
    getWeight: { value: Float32Array; size: 1 }
  }
}

/** Precompute every frame once, so moving the slider only swaps references. */
export function buildHeatmapFrames(plan: PlanResponse): HeatmapFrameData[] {
  const grid = plan.heatmap_grid
  return plan.heatmap_frames.map((frame) => {
    const known = frame.scores.flatMap((score, i) => (score === null ? [] : [i]))
    const positions = new Float32Array(known.length * 2)
    const weights = new Float32Array(known.length)
    known.forEach((gridIndex, i) => {
      positions[i * 2] = grid[gridIndex][0]
      positions[i * 2 + 1] = grid[gridIndex][1]
      weights[i] = frame.scores[gridIndex]!
    })
    return {
      length: known.length,
      attributes: {
        getPosition: { value: positions, size: 2 },
        getWeight: { value: weights, size: 1 },
      },
    }
  })
}

/** Grid spacing in degrees (the backend uses a regular grid on multiples of 0.1 degree). */
export function gridStepDegrees(grid: LonLat[]): number {
  const lats = [...new Set(grid.map((p) => p[1]))].sort((a, b) => a - b)
  let step = Infinity
  for (let i = 1; i < lats.length; i++) step = Math.min(step, lats[i] - lats[i - 1])
  return Number.isFinite(step) ? step : 0.5
}

/** Heatmap radius: 3.5 grid steps, so neighbouring grid points blend smoothly at any zoom. */
export function heatmapRadiusPixels(stepDegrees: number, zoom: number): number {
  const pixelsPerDegree = (512 * 2 ** zoom) / 360
  return Math.min(Math.max(stepDegrees * pixelsPerDegree * 3.5, 16), 300)
}

// Score domain [0, 5) split into five bands, one per level: the whole part of a score is its level.
const HEAT_COLORS: Color[] = [
  [...LEVEL_RGB.LOW, 25], // faint, so calm weather shows the corridor without hiding the map
  [...LEVEL_RGB.MODERATE, 255],
  [...LEVEL_RGB.HIGH, 255],
  [...LEVEL_RGB.SEVERE, 255],
  [...LEVEL_RGB.NO_TRAVEL, 255],
]

export function buildHeatmapLayer(data: HeatmapFrameData, visible: boolean, radiusPixels: number): Layer {
  return new HeatmapLayer({
    id: 'weather-heatmap',
    data,
    visible,
    radiusPixels,
    aggregation: 'MEAN',
    colorDomain: [0, 5],
    colorRange: HEAT_COLORS,
    opacity: 0.55,
    // Each new frame re-renders the weights texture. The 2048 px default held slider dragging
    // at ~33 fps on an integrated GPU; 1024 px still dropped frames. Smoothness comes from the
    // wide radius instead (heatmapRadiusPixels). See README, Performance.
    weightsTextureSize: 512,
  })
}
