import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { formatDateTime, formatMiles } from '../format'
import { LEVEL_LABELS, levelCss } from '../risk'
import type { CheckpointDatum } from './layers'

export default function CheckpointPopup({ datum, timeZone }: { datum: CheckpointDatum; timeZone: string }) {
  const { checkpoint: c, routeName } = datum
  return (
    <Box sx={{ minWidth: 200 }}>
      <Stack direction="row" spacing={1} sx={{ alignItems: 'center', mb: 0.5, pr: 2 }}>
        <Typography variant="subtitle2">
          {routeName} · {formatMiles(c.mile)}
        </Typography>
        <Chip
          size="small"
          label={c.level ? LEVEL_LABELS[c.level] : 'No forecast'}
          sx={{ bgcolor: levelCss(c.level), color: 'white', height: 20 }}
        />
      </Stack>
      <Typography variant="body2">ETA {formatDateTime(c.eta, timeZone)}</Typography>
      {c.no_forecast ? (
        <Typography variant="body2" color="text.secondary">
          The ETA is beyond the weather forecast, so this checkpoint is not scored.
        </Typography>
      ) : (
        <>
          <Typography variant="body2" color="text.secondary">
            Forecast for {c.forecast_time ? formatDateTime(c.forecast_time, timeZone) : 'n/a'}
          </Typography>
          <Typography variant="body2" sx={{ mt: 0.5 }}>
            Wind {c.wind_mph} mph · Rain {c.rain_in_hr} in/hr · Snow {c.snow_in_hr} in/hr
          </Typography>
          {c.cause && (
            <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
              Why: {c.cause.rule}
            </Typography>
          )}
        </>
      )}
    </Box>
  )
}
