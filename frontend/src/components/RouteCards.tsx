import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import WarningAmberIcon from '@mui/icons-material/WarningAmber'
import Box from '@mui/material/Box'
import Card from '@mui/material/Card'
import CardActionArea from '@mui/material/CardActionArea'
import CardContent from '@mui/material/CardContent'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { memo, useEffect, useRef, type ReactNode } from 'react'
import type { Level, PlanResponse, Route } from '../api/types'
import { formatDateTime, formatDuration, formatMiles } from '../format'
import { LEVEL_LABELS, LEVELS, NO_FORECAST_LABEL, levelCss, routeBadgeCss } from '../risk'

function LevelBar({ route }: { route: Route }) {
  const { miles_by_level: miles, no_forecast_miles: unknown } = route.summary
  const parts = [
    ...LEVELS.map((level) => ({ key: level, label: LEVEL_LABELS[level], miles: miles[level], color: levelCss(level) })),
    { key: 'none', label: NO_FORECAST_LABEL, miles: unknown, color: levelCss(null) },
  ].filter((part) => part.miles > 0)
  const total = route.distance_miles || 1
  return (
    <Box>
      <Box
        sx={{ display: 'flex', height: 10, borderRadius: 5, overflow: 'hidden', bgcolor: 'grey.200' }}
        role="img"
        aria-label={parts.map((p) => `${p.label} ${formatMiles(p.miles)}`).join(', ')}
      >
        {parts.map((part) => (
          <Tooltip key={part.key} title={`${part.label}: ${formatMiles(part.miles)}`}>
            <Box sx={{ width: `${(part.miles / total) * 100}%`, bgcolor: part.color }} />
          </Tooltip>
        ))}
      </Box>
      <Stack direction="row" sx={{ flexWrap: 'wrap', columnGap: 1.5, mt: 0.5 }}>
        {parts.map((part) => (
          <Typography key={part.key} variant="caption" color="text.secondary">
            <Box component="span" sx={{ color: part.color, fontWeight: 700 }}>
              ●
            </Box>{' '}
            {part.label} {formatMiles(part.miles)}
          </Typography>
        ))}
      </Stack>
    </Box>
  )
}

/** The worst level a route passes through, or null if none of it has a forecast. */
function worstLevel(route: Route): Level | null {
  return [...LEVELS].reverse().find((level) => route.summary.miles_by_level[level] > 0) ?? null
}

function Stat({ label, value }: { label: string; value: ReactNode }) {
  return (
    <Box sx={{ minWidth: 0 }}>
      <Typography variant="caption" sx={{ display: 'block', opacity: 0.8, lineHeight: 1.2 }}>
        {label}
      </Typography>
      <Typography variant="subtitle2" sx={{ fontWeight: 700, lineHeight: 1.3 }}>
        {value}
      </Typography>
    </Box>
  )
}

interface RecommendationProps {
  route: Route
  number: number
  reason: string
  timeZone: string
}

/** The result: which route to take, its key numbers and why. */
function Recommendation({ route, number, reason, timeZone }: RecommendationProps) {
  // If even the best route has No Travel conditions, say so instead of presenting it as safe.
  const warning = route.summary.no_travel
  const worst = worstLevel(route)
  const accent = warning ? levelCss('NO_TRAVEL') : routeBadgeCss(true)
  return (
    <Box
      component="section"
      aria-label="Recommendation"
      sx={{ borderRadius: 2, overflow: 'hidden', bgcolor: accent, color: 'white', boxShadow: 3 }}
    >
      <Box sx={{ p: 2 }}>
        <Stack direction="row" spacing={0.75} sx={{ alignItems: 'center', mb: 1 }}>
          {warning ? <WarningAmberIcon fontSize="small" /> : <CheckCircleIcon fontSize="small" />}
          <Typography variant="overline" sx={{ lineHeight: 1.5, fontWeight: 700, letterSpacing: 1 }}>
            {warning ? 'Least risky, but every route has No Travel conditions' : 'Recommended route'}
          </Typography>
        </Stack>
        <Stack direction="row" spacing={1.25} sx={{ alignItems: 'center' }}>
          <Box
            component="span"
            sx={{
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              width: 36,
              height: 36,
              borderRadius: '50%',
              bgcolor: 'white',
              color: accent,
              fontSize: 18,
              fontWeight: 800,
              flexShrink: 0,
            }}
          >
            {number}
          </Box>
          <Typography variant="h5" component="h2" sx={{ fontWeight: 700 }}>
            {route.name}
          </Typography>
        </Stack>
        <Box
          sx={{
            display: 'grid',
            gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
            gap: 1.5,
            mt: 1.75,
          }}
        >
          <Stat label="Distance" value={formatMiles(route.distance_miles)} />
          <Stat label="Drive time" value={formatDuration(route.duration_s)} />
          <Stat label="Arrives" value={formatDateTime(route.arrival, timeZone)} />
          <Stat
            label="Worst weather"
            value={
              <Stack direction="row" spacing={0.5} sx={{ alignItems: 'center' }}>
                <Box
                  component="span"
                  sx={{ width: 10, height: 10, borderRadius: '50%', bgcolor: levelCss(worst), border: '1.5px solid white' }}
                />
                <span>{worst ? LEVEL_LABELS[worst] : NO_FORECAST_LABEL}</span>
              </Stack>
            }
          />
        </Box>
      </Box>
      <Box sx={{ px: 2, py: 1.5, bgcolor: 'rgba(0, 0, 0, 0.18)' }}>
        <Typography variant="body2">{reason}</Typography>
      </Box>
    </Box>
  )
}

/** The route's number, as drawn on its line on the map. */
export function RouteBadge({ number, recommended }: { number: number; recommended: boolean }) {
  return (
    <Box
      component="span"
      sx={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: 24,
        height: 24,
        borderRadius: '50%',
        bgcolor: routeBadgeCss(recommended),
        color: 'white',
        fontSize: 13,
        fontWeight: 700,
        flexShrink: 0,
      }}
    >
      {number}
    </Box>
  )
}

interface CardProps {
  route: Route
  number: number
  rank: number
  recommended: boolean
  selected: boolean
  timeZone: string
  onHover: (routeId: string | null) => void
  onSelect: (routeId: string) => void
}

function RouteCard({ route, number, rank, recommended, selected, timeZone, onHover, onSelect }: CardProps) {
  return (
    <Card
      variant="outlined"
      data-route-id={route.id}
      onMouseEnter={() => onHover(route.id)}
      onMouseLeave={() => onHover(null)}
      sx={{
        borderColor: selected ? 'secondary.main' : recommended ? 'primary.main' : undefined,
        borderWidth: selected || recommended ? 2 : 1,
      }}
    >
      <CardActionArea onClick={() => onSelect(route.id)} aria-pressed={selected}>
        <CardContent sx={{ '&:last-child': { pb: 2 } }}>
          <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1, flexWrap: 'wrap', rowGap: 0.5 }}>
            <RouteBadge number={number} recommended={recommended} />
            <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
              {route.name}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              rank {rank}
            </Typography>
            {recommended && <Chip label="Recommended" color="primary" size="small" />}
            {route.summary.no_travel && (
              <Chip label="No Travel" size="small" sx={{ bgcolor: levelCss('NO_TRAVEL'), color: 'white' }} />
            )}
            {route.generated && <Chip label="Generated alternative" size="small" variant="outlined" />}
          </Stack>
          <Typography variant="body2" sx={{ mb: 1 }}>
            {formatMiles(route.distance_miles)} · {formatDuration(route.duration_s)} · arrives{' '}
            {formatDateTime(route.arrival, timeZone)}
          </Typography>
          <LevelBar route={route} />
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
            Average risk {route.summary.average_risk?.toFixed(2) ?? 'n/a'} (0 Low to 4 No Travel)
          </Typography>
        </CardContent>
      </CardActionArea>
    </Card>
  )
}

interface Props {
  plan: PlanResponse
  selectedRouteId: string | null
  onHover: (routeId: string | null) => void
  onSelect: (routeId: string) => void
}

function RouteCards({ plan, selectedRouteId, onHover, onSelect }: Props) {
  const numbers = new Map(plan.routes.map((route, index) => [route.id, index + 1]))
  const byId = new Map(plan.routes.map((route) => [route.id, route]))
  const ordered = plan.ranking.order.map((id) => byId.get(id)).filter((route) => route !== undefined)
  const recommended = byId.get(plan.ranking.recommended_id)

  // When a route is selected from the map, bring its card into view in the side panel. Only on wide
  // screens, where the panel scrolls on its own; on phones it would scroll the map out of view.
  const list = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!selectedRouteId || !window.matchMedia('(min-width: 900px)').matches) return
    list.current
      ?.querySelector(`[data-route-id="${CSS.escape(selectedRouteId)}"]`)
      ?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }, [selectedRouteId])

  return (
    <Stack spacing={1.5} ref={list}>
      {recommended && (
        <Recommendation
          route={recommended}
          number={numbers.get(recommended.id)!}
          reason={plan.ranking.reason}
          timeZone={plan.request.timezone}
        />
      )}
      <Typography variant="caption" color="text.secondary">
        Hover a card or a route line to highlight it; click either to zoom to that route. Times are {plan.request.timezone_abbreviation} (origin).
      </Typography>
      {ordered.map((route, index) => (
        <RouteCard
          key={route.id}
          route={route}
          number={numbers.get(route.id)!}
          rank={index + 1}
          recommended={route.id === plan.ranking.recommended_id}
          selected={route.id === selectedRouteId}
          timeZone={plan.request.timezone}
          onHover={onHover}
          onSelect={onSelect}
        />
      ))}
    </Stack>
  )
}

export default memo(RouteCards)
