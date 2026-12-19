import Button from '@mui/material/Button'
import InputAdornment from '@mui/material/InputAdornment'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { type FormEvent, useState } from 'react'
import type { Interval, PlanInput, Place } from '../api/types'
import { localInputToIso, toLocalInputValue } from '../format'
import PlaceInput from './PlaceInput'

const MAX_LOAD_LB = 80_000
const HOURS_AHEAD = 48
const QUARTER_HOUR_MS = 15 * 60_000

function nextQuarterHour(): Date {
  return new Date(Math.ceil(Date.now() / QUARTER_HOUR_MS) * QUARTER_HOUR_MS)
}

interface Props {
  loading: boolean
  serverErrors?: Record<string, string[]>
  onSubmit: (input: PlanInput) => void
}

export default function PlanForm({ loading, serverErrors, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | string | null>(null)
  const [destination, setDestination] = useState<Place | string | null>(null)
  const [departure, setDeparture] = useState(() => toLocalInputValue(nextQuarterHour()))
  const [load, setLoad] = useState('40000')
  const [intervalMiles, setIntervalMiles] = useState<Interval>(25)
  const [errors, setErrors] = useState<Record<string, string>>({})
  const [openedAt] = useState(() => new Date()) // bounds for the date picker; submit re-checks against now

  const fieldError = (name: string) => errors[name] ?? serverErrors?.[name]?.[0]

  function validate(): Record<string, string> {
    const found: Record<string, string> = {}
    if (!origin) found.origin = 'Enter an origin.'
    if (!destination) found.destination = 'Enter a destination.'
    const loadLb = Number(load)
    if (!Number.isFinite(loadLb) || loadLb < 1 || loadLb > MAX_LOAD_LB) {
      found.load_lb = 'Load must be between 1 and 80,000 lb.'
    }
    const departs = new Date(departure).getTime()
    const now = Date.now()
    if (!departure || Number.isNaN(departs)) found.departure = 'Choose a departure time.'
    else if (departs < now - QUARTER_HOUR_MS) found.departure = 'Departure must not be in the past.'
    else if (departs > now + HOURS_AHEAD * 3_600_000) found.departure = 'Departure must be within 48 hours.'
    return found
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const found = validate()
    setErrors(found)
    if (Object.keys(found).length > 0 || !origin || !destination) return
    onSubmit({
      origin,
      destination,
      departure: localInputToIso(departure),
      load_lb: Number(load),
      interval_miles: intervalMiles,
    })
  }

  return (
    <Stack component="form" spacing={2} onSubmit={submit} noValidate>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} error={fieldError('origin')} />
      <PlaceInput
        label="Destination"
        value={destination}
        onChange={setDestination}
        error={fieldError('destination')}
      />
      <Stack direction="row" spacing={2}>
        <TextField
          label="Departure"
          type="datetime-local"
          value={departure}
          onChange={(e) => setDeparture(e.target.value)}
          error={Boolean(fieldError('departure'))}
          helperText={fieldError('departure')}
          required
          sx={{ flex: 3 }}
          slotProps={{
            inputLabel: { shrink: true },
            htmlInput: {
              min: toLocalInputValue(openedAt),
              max: toLocalInputValue(new Date(openedAt.getTime() + HOURS_AHEAD * 3_600_000)),
            },
          }}
        />
        <TextField
          label="Load"
          type="number"
          value={load}
          onChange={(e) => setLoad(e.target.value)}
          error={Boolean(fieldError('load_lb'))}
          helperText={fieldError('load_lb')}
          required
          sx={{ flex: 2 }}
          slotProps={{
            input: { endAdornment: <InputAdornment position="end">lb</InputAdornment> },
            htmlInput: { min: 1, max: MAX_LOAD_LB, step: 500 },
          }}
        />
      </Stack>
      <Stack direction="row" spacing={2} sx={{ alignItems: 'center' }}>
        <Typography variant="body2" color="text.secondary">
          Weather every
        </Typography>
        <ToggleButtonGroup
          size="small"
          exclusive
          value={intervalMiles}
          onChange={(_, next: Interval | null) => next && setIntervalMiles(next)}
          aria-label="Weather sampling interval"
        >
          {[10, 25, 50].map((miles) => (
            <ToggleButton key={miles} value={miles}>
              {miles} mi
            </ToggleButton>
          ))}
        </ToggleButtonGroup>
      </Stack>
      <Button type="submit" variant="contained" size="large" disabled={loading}>
        {loading ? 'Planning…' : 'Plan routes'}
      </Button>
    </Stack>
  )
}
