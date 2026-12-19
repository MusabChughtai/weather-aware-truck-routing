import Box from '@mui/material/Box'
import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Tooltip from '@mui/material/Tooltip'
import Typography from '@mui/material/Typography'
import { memo } from 'react'
import type { PlanResponse, Route } from '../api/types'
import { formatDateTime, formatDuration, formatMiles } from '../format'
import { LEVEL_LABELS, LEVELS, NO_FORECAST_LABEL, levelCss } from '../risk'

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

function RouteCard({ route, rank, recommended }: { route: Route; rank: number; recommended: boolean }) {
  return (
    <Card
      variant="outlined"
      sx={{ borderColor: recommended ? 'primary.main' : undefined, borderWidth: recommended ? 2 : 1 }}
    >
      <CardContent sx={{ '&:last-child': { pb: 2 } }}>
        <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 1, flexWrap: 'wrap', rowGap: 0.5 }}>
          <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>
            {rank}. {route.name}
          </Typography>
          {recommended && <Chip label="Recommended" color="primary" size="small" />}
          {route.summary.no_travel && <Chip label="No Travel" size="small" sx={{ bgcolor: levelCss('NO_TRAVEL'), color: 'white' }} />}
          {route.generated && <Chip label="Generated alternative" size="small" variant="outlined" />}
        </Stack>
        <Typography variant="body2" sx={{ mb: 1 }}>
          {formatMiles(route.distance_miles)} · {formatDuration(route.duration_s)} · arrives{' '}
          {formatDateTime(route.arrival)}
        </Typography>
        <LevelBar route={route} />
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
          Average risk {route.summary.average_risk?.toFixed(2) ?? 'n/a'} (0 Low to 4 No Travel)
        </Typography>
      </CardContent>
    </Card>
  )
}

function RouteCards({ plan }: { plan: PlanResponse }) {
  const byId = new Map(plan.routes.map((route) => [route.id, route]))
  const ordered = plan.ranking.order.map((id) => byId.get(id)!).filter(Boolean)
  return (
    <Stack spacing={1.5}>
      <Typography variant="body2" sx={{ bgcolor: 'primary.50', p: 1.5, borderRadius: 1, border: 1, borderColor: 'primary.light' }}>
        {plan.ranking.reason}
      </Typography>
      {ordered.map((route, index) => (
        <RouteCard
          key={route.id}
          route={route}
          rank={index + 1}
          recommended={route.id === plan.ranking.recommended_id}
        />
      ))}
    </Stack>
  )
}

export default memo(RouteCards)
