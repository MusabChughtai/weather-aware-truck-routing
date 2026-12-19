import Button from '@mui/material/Button'
import InputAdornment from '@mui/material/InputAdornment'
import Stack from '@mui/material/Stack'
import TextField from '@mui/material/TextField'
import ToggleButton from '@mui/material/ToggleButton'
import ToggleButtonGroup from '@mui/material/ToggleButtonGroup'
import Typography from '@mui/material/Typography'
import { type FormEvent, useEffect, useState } from 'react'
import { timeZoneAt } from '../api/client'
import type { Interval, PlanInput, Place } from '../api/types'
import { BROWSER_TIME_ZONE, zoneAbbreviation, zonedInputValue } from '../format'
import PlaceInput from './PlaceInput'

const MAX_LOAD_LB = 80_000
const HOUR_MS = 3_600_000
const QUARTER_HOUR_MS = 15 * 60_000
const HOURS_AHEAD = 48

const DENVER: Place = { label: 'Denver, CO', lat: 39.738453, lon: -104.984853 }
const SALT_LAKE_CITY: Place = { label: 'Salt Lake City, UT', lat: 40.759505, lon: -111.888229 }
const CHICAGO: Place = { label: 'Chicago, IL', lat: 41.883229, lon: -87.632398 }

const EXAMPLES = [
  { label: 'Denver, CO to Salt Lake City, UT (45,000 lb)', origin: DENVER, destination: SALT_LAKE_CITY, load: 45_000, zone: 'America/Denver' },
  { label: 'Chicago, IL to Denver, CO (20,000 lb)', origin: CHICAGO, destination: DENVER, load: 20_000, zone: 'America/Chicago' },
]

/** The next quarter hour, as local time in `zone`. */
function defaultDeparture(zone: string): string {
  return zonedInputValue(new Date(Math.ceil(Date.now() / QUARTER_HOUR_MS) * QUARTER_HOUR_MS), zone)
}

interface Props {
  loading: boolean
  serverErrors?: Record<string, string[]>
  onSubmit: (input: PlanInput) => void
}

export default function PlanForm({ loading, serverErrors, onSubmit }: Props) {
  const [origin, setOrigin] = useState<Place | string | null>(null)
  const [destination, setDestination] = useState<Place | string | null>(null)
  // Departure is wall-clock time at the origin. Until the origin's zone is known we use the browser's.
  const [zone, setZone] = useState<string | null>(null)
  const [departure, setDeparture] = useState(() => defaultDeparture(BROWSER_TIME_ZONE))
  const [departureEdited, setDepartureEdited] = useState(false)
  const [load, setLoad] = useState('40000')
  const [intervalMiles, setIntervalMiles] = useState<Interval>(25)
  const [errors, setErrors] = useState<Record<string, string>>({})

  // Look up the origin's time zone once a suggestion is picked.
  const originPlace = origin !== null && typeof origin === 'object' ? origin : null
  useEffect(() => {
    if (!originPlace) return
    const controller = new AbortController()
    timeZoneAt(originPlace.lat, originPlace.lon, controller.signal)
      .then((found) => {
        setZone(found)
        if (!departureEdited) setDeparture(defaultDeparture(found))
      })
      .catch(() => {}) // the server still applies the origin's zone on submit
    return () => controller.abort()
  }, [originPlace, departureEdited])

  const fieldError = (name: string) => errors[name] ?? serverErrors?.[name]?.[0]
  const knownZone = originPlace ? zone : null

  function validate(): Record<string, string> {
    const found: Record<string, string> = {}
    if (!origin) found.origin = 'Enter an origin.'
    if (!destination) found.destination = 'Enter a destination.'
    const loadLb = Number(load)
    if (!Number.isFinite(loadLb) || loadLb < 1 || loadLb > MAX_LOAD_LB) {
      found.load_lb = 'Load must be between 1 and 80,000 lb.'
    }
    if (!departure) found.departure = 'Choose a departure time.'
    else if (knownZone) {
      // Wall-clock strings in the same zone compare correctly as text.
      const now = Date.now()
      if (departure < zonedInputValue(new Date(now - QUARTER_HOUR_MS), knownZone)) {
        found.departure = 'Departure must not be in the past.'
      } else if (departure > zonedInputValue(new Date(now + HOURS_AHEAD * HOUR_MS), knownZone)) {
        found.departure = 'Departure must be within 48 hours.'
      }
    }
    return found
  }

  function submit(event: FormEvent) {
    event.preventDefault()
    const found = validate()
    setErrors(found)
    if (Object.keys(found).length > 0 || !origin || !destination) return
    onSubmit({ origin, destination, departure, load_lb: Number(load), interval_miles: intervalMiles })
  }

  function runExample(example: (typeof EXAMPLES)[number]) {
    const start = defaultDeparture(example.zone)
    setOrigin(example.origin)
    setDestination(example.destination)
    setLoad(String(example.load))
    setZone(example.zone)
    setDeparture(start)
    setDepartureEdited(false)
    setErrors({})
    onSubmit({
      origin: example.origin,
      destination: example.destination,
      departure: start,
      load_lb: example.load,
      interval_miles: intervalMiles,
    })
  }

  const [openedAt] = useState(() => new Date()) // bounds for the date picker; submit re-checks
  const inputZone = knownZone ?? BROWSER_TIME_ZONE
  const departureHelp =
    fieldError('departure') ??
    (knownZone ? `Local time at the origin (${zoneAbbreviation(knownZone)})` : 'Local time at the origin')

  return (
    <Stack component="form" spacing={2} onSubmit={submit} noValidate>
      <PlaceInput label="Origin" value={origin} onChange={setOrigin} error={fieldError('origin')} />
      <PlaceInput
        label="Destination"
        value={destination}
        onChange={setDestination}
        error={fieldError('destination')}
      />
      <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
        <TextField
          label="Departure"
          type="datetime-local"
          value={departure}
          onChange={(e) => {
            setDeparture(e.target.value)
            setDepartureEdited(true)
          }}
          error={Boolean(fieldError('departure'))}
          helperText={departureHelp}
          required
          sx={{ flex: 3 }}
          slotProps={{
            inputLabel: { shrink: true },
            htmlInput: {
              min: zonedInputValue(openedAt, inputZone),
              max: zonedInputValue(new Date(openedAt.getTime() + HOURS_AHEAD * HOUR_MS), inputZone),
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
      <Stack spacing={0.75}>
        <Typography variant="caption" color="text.secondary">
          Or try an example, leaving at the next quarter hour:
        </Typography>
        {EXAMPLES.map((example) => (
          <Button
            key={example.label}
            variant="outlined"
            size="small"
            disabled={loading}
            onClick={() => runExample(example)}
            sx={{ justifyContent: 'flex-start', textTransform: 'none' }}
          >
            {example.label}
          </Button>
        ))}
      </Stack>
    </Stack>
  )
}
