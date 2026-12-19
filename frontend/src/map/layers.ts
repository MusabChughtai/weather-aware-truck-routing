import { HeatmapLayer } from '@deck.gl/aggregation-layers'
import type { Color, Layer } from '@deck.gl/core'
import { PathLayer, ScatterplotLayer } from '@deck.gl/layers'
import type { Checkpoint, LonLat, PlanResponse } from '../api/types'
import { LEVEL_RGB, levelRgb } from '../risk'

interface SegmentDatum {
  path: LonLat[]
  color: [number, number, number]
  recommended: boolean
}

export interface CheckpointDatum {
  routeName: string
  recommended: boolean
  checkpoint: Checkpoint
}

/** Route and checkpoint layers. Built once per plan; the heatmap slider never touches them. */
export function buildRouteLayers(plan: PlanResponse): Layer[] {
  const recommendedId = plan.ranking.recommended_id
  // Draw the recommended route last so it sits on top where routes share roads.
  const routes = [...plan.routes].sort(
    (a, b) => Number(a.id === recommendedId) - Number(b.id === recommendedId),
  )
  const segments: SegmentDatum[] = []
  const checkpoints: CheckpointDatum[] = []
  for (const route of routes) {
    const recommended = route.id === recommendedId
    for (const segment of route.segments) {
      segments.push({
        path: route.geometry.slice(segment.start_index, segment.end_index + 1),
        color: levelRgb(segment.level),
        recommended,
      })
    }
    for (const checkpoint of route.checkpoints) {
      checkpoints.push({ routeName: route.name, recommended, checkpoint })
    }
  }

  return [
    new PathLayer<SegmentDatum>({
      id: 'route-casing',
      data: segments,
      getPath: (d) => d.path,
      getColor: [255, 255, 255],
      getWidth: (d) => (d.recommended ? 11 : 7),
      widthUnits: 'pixels',
      capRounded: true,
      jointRounded: true,
    }),
    new PathLayer<SegmentDatum>({
      id: 'route-segments',
      data: segments,
      getPath: (d) => d.path,
      getColor: (d) => [...d.color, d.recommended ? 255 : 190],
      getWidth: (d) => (d.recommended ? 7 : 4),
      widthUnits: 'pixels',
      capRounded: true,
      jointRounded: true,
    }),
    new ScatterplotLayer<CheckpointDatum>({
      id: 'checkpoints',
      data: checkpoints,
      getPosition: (d) => [d.checkpoint.lon, d.checkpoint.lat],
      getFillColor: (d) => levelRgb(d.checkpoint.level),
      getLineColor: [255, 255, 255],
      getRadius: (d) => (d.recommended ? 6 : 4.5),
      radiusUnits: 'pixels',
      stroked: true,
      lineWidthUnits: 'pixels',
      getLineWidth: 1.5,
      pickable: true,
    }),
  ]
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

/** Heatmap radius so neighbouring grid points blend at any zoom. */
export function heatmapRadiusPixels(stepDegrees: number, zoom: number): number {
  const pixelsPerDegree = (512 * 2 ** zoom) / 360
  return Math.min(Math.max(stepDegrees * pixelsPerDegree * 2.5, 16), 220)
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
    // Each new frame re-renders the weights texture. The grid has a few hundred points,
    // so 512 px is plenty and 16x cheaper than the 2048 px default, which keeps slider
    // dragging at 60 fps on integrated GPUs.
    weightsTextureSize: 512,
  })
}
