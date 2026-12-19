import Box from '@mui/material/Box'
import Card from '@mui/material/Card'
import CardActionArea from '@mui/material/CardActionArea'
import CardContent from '@mui/material/CardContent'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { memo } from 'react'
import type { PlanResponse, Route } from '../api/types'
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
  return (
    <Stack spacing={1.5}>
      <Typography
        variant="body2"
        sx={{ p: 1.5, borderRadius: 1, border: 1, borderColor: 'primary.light' }}
      >
        {plan.ranking.reason}
      </Typography>
      <Typography variant="caption" color="text.secondary">
        Hover a route to highlight it on the map; click to zoom to it. Times are {plan.request.timezone_abbreviation} (origin).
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
