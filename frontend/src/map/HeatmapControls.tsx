import PauseIcon from '@mui/icons-material/Pause'
import PlayArrowIcon from '@mui/icons-material/PlayArrow'
import FormControlLabel from '@mui/material/FormControlLabel'
import IconButton from '@mui/material/IconButton'
import Paper from '@mui/material/Paper'
import Slider from '@mui/material/Slider'
import Stack from '@mui/material/Stack'
import Switch from '@mui/material/Switch'
import Typography from '@mui/material/Typography'
import { useEffect, useState } from 'react'
import type { HeatmapFrame } from '../api/types'
import { formatDateTime } from '../format'

const PLAY_STEP_MS = 400

interface Props {
  frames: HeatmapFrame[]
  timeZone: string
  frame: number
  onFrameChange: (frame: number) => void
  visible: boolean
  onVisibleChange: (visible: boolean) => void
}

/** Heatmap toggle, play button and 0-48 h slider. Only ever selects frames already in memory. */
export default function HeatmapControls({ frames, timeZone, frame, onFrameChange, visible, onVisibleChange }: Props) {
  const [playing, setPlaying] = useState(false)
  const last = frames.length - 1

  const isPlaying = playing && visible && frame < last // stops by itself at the last hour

  useEffect(() => {
    if (!isPlaying) return
    const timer = window.setTimeout(() => onFrameChange(frame + 1), PLAY_STEP_MS)
    return () => window.clearTimeout(timer)
  }, [isPlaying, frame, onFrameChange])

  const togglePlay = () => {
    if (!isPlaying && frame >= last) onFrameChange(0)
    setPlaying(!isPlaying)
  }

  const current = frames[frame]
  return (
    <Paper
      elevation={3}
      sx={{
        position: 'absolute',
        left: { xs: 8, sm: 16 },
        right: { xs: 8, sm: 16 },
        bottom: { xs: 36, sm: 32 }, // above the map attribution
        zIndex: 3,
        mx: 'auto',
        maxWidth: 720,
        px: 2,
        py: 1,
      }}
    >
      <Stack direction="row" spacing={1.5} sx={{ alignItems: 'center' }}>
        <FormControlLabel
          control={
            <Switch
              checked={visible}
              onChange={(e) => onVisibleChange(e.target.checked)}
              size="small"
              slotProps={{ input: { 'aria-label': 'Show heatmap' } }}
            />
          }
          label={
            <Typography variant="body2" sx={{ display: { xs: 'none', sm: 'block' } }}>
              Heatmap
            </Typography>
          }
          sx={{ mr: 0 }}
        />
        <IconButton
          onClick={togglePlay}
          disabled={!visible}
          aria-label={isPlaying ? 'Pause forecast animation' : 'Play forecast animation'}
          size="small"
        >
          {isPlaying ? <PauseIcon /> : <PlayArrowIcon />}
        </IconButton>
        <Slider
          value={frame}
          min={0}
          max={last}
          step={1}
          onChange={(_, value) => onFrameChange(value as number)}
          disabled={!visible}
          aria-label="Forecast hour after departure"
          valueLabelDisplay="off"
          sx={{ flex: 1, minWidth: 80 }}
        />
        <Typography variant="body2" sx={{ minWidth: { xs: '16ch', sm: '23ch' }, textAlign: 'right', whiteSpace: 'nowrap', fontVariantNumeric: 'tabular-nums' }}>
          {current ? formatDateTime(current.time, timeZone) : ''}
          <Typography component="span" variant="caption" color="text.secondary" sx={{ display: { xs: 'none', sm: 'inline' } }}>
            {' '}(+{frame} h)
          </Typography>
        </Typography>
      </Stack>
      <Typography variant="caption" color="text.secondary" component="p" sx={{ lineHeight: 1.3 }}>
        Heatmap: conditions at the selected hour. Route colours: weather when the truck reaches each checkpoint.
      </Typography>
    </Paper>
  )
}
