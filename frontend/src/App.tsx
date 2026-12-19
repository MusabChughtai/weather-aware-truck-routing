import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useRef, useState } from 'react'
import { ApiError, planTrip } from './api/client'
import type { PlanInput, PlanResponse } from './api/types'
import PlanForm from './components/PlanForm'
import PlanProgress from './components/PlanProgress'
import RouteCards from './components/RouteCards'
import MapView from './map/MapView'

type Status =
  | { kind: 'idle' }
  | { kind: 'loading' }
  | { kind: 'error'; message: string; fields?: Record<string, string[]> }
  | { kind: 'done'; plan: PlanResponse }

export default function App() {
  const [status, setStatus] = useState<Status>({ kind: 'idle' })
  const controller = useRef<AbortController | null>(null)

  async function submit(input: PlanInput) {
    controller.current?.abort()
    const current = new AbortController()
    controller.current = current
    setStatus({ kind: 'loading' })
    try {
      const plan = await planTrip(input, current.signal)
      setStatus({ kind: 'done', plan })
    } catch (error) {
      if (current.signal.aborted) return
      setStatus({
        kind: 'error',
        message: error instanceof ApiError ? error.message : 'Something went wrong. Please try again.',
        fields: error instanceof ApiError ? error.fields : undefined,
      })
    }
  }

  const plan = status.kind === 'done' ? status.plan : null
  return (
    <Box sx={{ display: 'flex', flexDirection: { xs: 'column', md: 'row' }, height: { md: '100%' } }}>
      <Box
        component="aside"
        sx={{
          width: { md: 420 },
          flexShrink: 0,
          overflowY: { md: 'auto' },
          borderRight: { md: 1 },
          borderColor: 'divider',
          order: { xs: 2, md: 1 },
          p: 2,
        }}
      >
        <Stack spacing={2}>
          <Box>
            <Typography variant="h6" component="h1">
              Weather-Aware Truck Routing
            </Typography>
            <Typography variant="body2" color="text.secondary">
              Compare three truck routes by forecast weather risk, load and travel time.
            </Typography>
          </Box>
          <PlanForm
            loading={status.kind === 'loading'}
            serverErrors={status.kind === 'error' ? status.fields : undefined}
            onSubmit={submit}
          />
          {status.kind === 'loading' && <PlanProgress />}
          {status.kind === 'error' && <Alert severity="error">{status.message}</Alert>}
          {status.kind === 'idle' && (
            <Typography variant="body2" color="text.secondary">
              Enter an origin, destination, departure and load to see ranked routes, checkpoint weather and a
              48-hour risk heatmap.
            </Typography>
          )}
          {plan && <RouteCards plan={plan} />}
        </Stack>
      </Box>
      <Box
        component="main"
        sx={{ position: 'relative', flex: 1, minHeight: { xs: '60vh', md: 0 }, order: { xs: 1, md: 2 } }}
      >
        <MapView plan={plan} />
      </Box>
    </Box>
  )
}
