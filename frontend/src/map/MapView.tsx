import type { PickingInfo } from '@deck.gl/core'
import { MapboxOverlay, type MapboxOverlayProps } from '@deck.gl/mapbox'
import Box from '@mui/material/Box'
import { setWorkerUrl } from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import maplibreWorkerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import Map, { NavigationControl, Popup, useControl, type MapRef } from 'react-map-gl/maplibre'
import type { PlanResponse } from '../api/types'
import CheckpointPopup from './CheckpointPopup'
import HeatmapControls from './HeatmapControls'
import Legend from './Legend'
import {
  buildHeatmapFrames,
  buildHeatmapLayer,
  buildRouteData,
  buildRouteLayers,
  gridStepDegrees,
  heatmapRadiusPixels,
  type CheckpointDatum,
} from './layers'

// MapLibre 6 loads its tile worker from a file next to its own module, which the bundler
// does not emit; point it at the worker Vite builds instead.
setWorkerUrl(maplibreWorkerUrl)

const MAP_STYLE = 'https://tiles.openfreemap.org/styles/positron'
const INITIAL_VIEW = { longitude: -97, latitude: 39, zoom: 3.4 }

function DeckOverlay(props: MapboxOverlayProps) {
  const overlay = useControl<MapboxOverlay>(() => new MapboxOverlay(props))
  overlay.setProps(props)
  return null
}

function routeBounds(plan: PlanResponse, routeId: string | null): [[number, number], [number, number]] {
  let west = Infinity, south = Infinity, east = -Infinity, north = -Infinity
  for (const route of plan.routes.filter((r) => routeId === null || r.id === routeId)) {
    for (const [lon, lat] of route.geometry) {
      west = Math.min(west, lon)
      east = Math.max(east, lon)
      south = Math.min(south, lat)
      north = Math.max(north, lat)
    }
  }
  return [[west, south], [east, north]]
}

interface Props {
  plan: PlanResponse | null
  /** Route drawn on top with the others dimmed (hovered card, else selected card). */
  highlightRouteId: string | null
  /** Route the map is fitted to; null fits all routes. */
  selectedRouteId: string | null
}

export default function MapView({ plan, highlightRouteId, selectedRouteId }: Props) {
  const mapRef = useRef<MapRef>(null)
  const [popup, setPopup] = useState<CheckpointDatum | null>(null)
  const [zoom, setZoom] = useState(INITIAL_VIEW.zoom)
  const [frame, setFrame] = useState(0)
  const [heatmapOn, setHeatmapOn] = useState(true)

  // A new plan starts at hour 0 with no popup (reset during render, not in an effect).
  const [shownPlan, setShownPlan] = useState(plan)
  if (plan !== shownPlan) {
    setShownPlan(plan)
    setFrame(0)
    setPopup(null)
  }

  // Everything derived from the plan is computed once per plan.
  const routeData = useMemo(() => (plan ? buildRouteData(plan) : null), [plan])
  const routeLayers = useMemo(
    () => (routeData ? buildRouteLayers(routeData, highlightRouteId) : []),
    [routeData, highlightRouteId],
  )
  const heatmapFrames = useMemo(() => (plan ? buildHeatmapFrames(plan) : []), [plan])
  const gridStep = useMemo(() => (plan ? gridStepDegrees(plan.heatmap_grid) : 1), [plan])

  // Only this layer changes when the slider moves: it swaps to a precomputed frame.
  const radius = heatmapRadiusPixels(gridStep, zoom)
  const frameData = heatmapFrames[frame]
  const heatmapLayer = useMemo(
    () => (frameData ? buildHeatmapLayer(frameData, heatmapOn, radius) : null),
    [frameData, heatmapOn, radius],
  )
  const layers = useMemo(
    () => (heatmapLayer ? [heatmapLayer, ...routeLayers] : routeLayers),
    [heatmapLayer, routeLayers],
  )

  const fitRoutes = useCallback(() => {
    if (plan) mapRef.current?.fitBounds(routeBounds(plan, selectedRouteId), { padding: 60, duration: 800 })
  }, [plan, selectedRouteId])
  // Fit on a new plan or selection, and once the map loads (the plan can arrive before the map chunk does).
  useEffect(fitRoutes, [fitRoutes])

  const onClick = useCallback((info: PickingInfo) => {
    setPopup((info.object as CheckpointDatum | undefined) ?? null)
  }, [])
  const getCursor = useCallback(
    ({ isHovering }: { isHovering: boolean }) => (isHovering ? 'pointer' : 'grab'),
    [],
  )

  return (
    <Box sx={{ position: 'absolute', inset: 0 }}>
      <Map
        ref={mapRef}
        initialViewState={INITIAL_VIEW}
        mapStyle={MAP_STYLE}
        onLoad={fitRoutes}
        onZoomEnd={(e) => setZoom(Math.round(e.viewState.zoom * 4) / 4)}
        style={{ width: '100%', height: '100%' }}
        attributionControl={{ compact: true }}
      >
        <DeckOverlay layers={layers} onClick={onClick} getCursor={getCursor} />
        <NavigationControl position="top-left" showCompass={false} />
        {popup && (
          <Popup
            longitude={popup.checkpoint.lon}
            latitude={popup.checkpoint.lat}
            onClose={() => setPopup(null)}
            closeOnClick={false}
            maxWidth="280px"
          >
            <CheckpointPopup datum={popup} timeZone={plan?.request.timezone ?? 'UTC'} />
          </Popup>
        )}
      </Map>
      <Legend />
      {plan && (
        <HeatmapControls
          frames={plan.heatmap_frames}
          timeZone={plan.request.timezone}
          frame={frame}
          onFrameChange={setFrame}
          visible={heatmapOn}
          onVisibleChange={setHeatmapOn}
        />
      )}
    </Box>
  )
}
