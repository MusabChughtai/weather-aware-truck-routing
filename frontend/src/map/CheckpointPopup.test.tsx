import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import type { Checkpoint } from '../api/types'
import { NO_FORECAST_CHECKPOINT, SEVERE_CHECKPOINT } from '../test/plan'
import CheckpointPopup from './CheckpointPopup'

function renderPopup(checkpoint: Checkpoint) {
  render(
    <CheckpointPopup
      datum={{ routeId: 'route-2', routeName: 'Route 2', recommended: false, checkpoint }}
      timeZone="America/Denver"
    />,
  )
}

describe('CheckpointPopup', () => {
  it('shows the ETA, forecast hour, conditions and the rule behind the level', () => {
    renderPopup(SEVERE_CHECKPOINT)
    expect(screen.getByText('Route 2 · 125 mi')).toBeInTheDocument()
    expect(screen.getByText('Severe')).toBeInTheDocument()
    expect(screen.getByText('ETA Sat, 7:48 am MST')).toBeInTheDocument()
    expect(screen.getByText('Forecast for Sat, 8:00 am MST')).toBeInTheDocument()
    expect(screen.getByText('Wind 43.1 mph · Rain 0 in/hr · Snow 0 in/hr')).toBeInTheDocument()
    expect(screen.getByText('Why: load rule: wind 35-44 mph with load > 40,000 lb is Severe')).toBeInTheDocument()
  })

  it('says a checkpoint past the forecast is not scored', () => {
    renderPopup(NO_FORECAST_CHECKPOINT)
    expect(screen.getByText('No forecast')).toBeInTheDocument()
    expect(screen.getByText('ETA Mon, 9:30 am MST')).toBeInTheDocument()
    expect(screen.getByText(/beyond the weather forecast, so this checkpoint is not scored/)).toBeInTheDocument()
    expect(screen.queryByText(/^Forecast for/)).not.toBeInTheDocument()
    expect(screen.queryByText(/^Wind/)).not.toBeInTheDocument()
    expect(screen.queryByText(/^Why:/)).not.toBeInTheDocument()
  })
})
