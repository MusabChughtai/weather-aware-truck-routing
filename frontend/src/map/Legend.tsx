import Box from '@mui/material/Box'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { memo } from 'react'
import { LEVEL_LABELS, LEVELS, NO_FORECAST_LABEL, levelCss } from '../risk'

function Legend() {
  const items = [
    ...LEVELS.map((level) => ({ key: level, label: LEVEL_LABELS[level], color: levelCss(level) })),
    { key: 'none', label: NO_FORECAST_LABEL, color: levelCss(null) },
  ]
  return (
    <Paper elevation={2} sx={{ position: 'absolute', top: 12, right: 12, px: 1.5, py: 1, zIndex: 3 }}>
      <Typography variant="caption" sx={{ fontWeight: 700, display: 'block', mb: 0.5 }}>
        Risk level
      </Typography>
      <Stack spacing={0.25}>
        {items.map((item) => (
          <Stack key={item.key} direction="row" spacing={1} sx={{ alignItems: 'center' }}>
            <Box sx={{ width: 14, height: 6, borderRadius: 3, bgcolor: item.color }} />
            <Typography variant="caption">{item.label}</Typography>
          </Stack>
        ))}
      </Stack>
    </Paper>
  )
}

export default memo(Legend)
