import Autocomplete from '@mui/material/Autocomplete'
import CircularProgress from '@mui/material/CircularProgress'
import TextField from '@mui/material/TextField'
import { useEffect, useState } from 'react'
import { geocode } from '../api/client'
import type { Place } from '../api/types'

const DEBOUNCE_MS = 250
const MIN_QUERY_LENGTH = 2

interface Props {
  label: string
  value: Place | string | null
  onChange: (value: Place | string | null) => void
  error?: string
}

/** US place autocomplete. Free text is allowed; the server then uses the best match. */
export default function PlaceInput({ label, value, onChange, error }: Props) {
  const [input, setInput] = useState('')
  const [options, setOptions] = useState<Place[]>([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    const query = input.trim()
    if (query.length < MIN_QUERY_LENGTH) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setLoading(true)
      geocode(query, controller.signal)
        .then(setOptions)
        .catch(() => setOptions([])) // suggestions are optional; the plan request reports real errors
        .finally(() => {
          if (!controller.signal.aborted) setLoading(false)
        })
    }, DEBOUNCE_MS)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [input])

  return (
    <Autocomplete
      freeSolo
      options={input.trim().length >= MIN_QUERY_LENGTH ? options : []}
      filterOptions={(x) => x}
      getOptionLabel={(option) => (typeof option === 'string' ? option : option.label)}
      isOptionEqualToValue={(a, b) => typeof b !== 'string' && a.label === b.label}
      value={value}
      onChange={(_, next) => onChange(next)}
      inputValue={input}
      onInputChange={(_, next, reason) => {
        setInput(next)
        if (reason === 'input') onChange(next || null)
      }}
      loading={loading}
      renderInput={(params) => (
        <TextField
          {...params}
          label={label}
          required
          error={Boolean(error)}
          helperText={error}
          slotProps={{
            ...params.slotProps,
            input: {
              ...params.slotProps.input,
              endAdornment: (
                <>
                  {loading && <CircularProgress color="inherit" size={18} />}
                  {params.slotProps.input.endAdornment}
                </>
              ),
            },
          }}
        />
      )}
    />
  )
}
