import { act, fireEvent, render, screen } from '@testing-library/react'
import { useState } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { FRAMES } from '../test/plan'
import HeatmapControls from './HeatmapControls'

// MapView holds the frame state in the real app; this stands in for it.
function Controls() {
  const [frame, setFrame] = useState(0)
  const [visible, setVisible] = useState(true)
  return (
    <HeatmapControls
      frames={FRAMES}
      timeZone="America/Denver"
      frame={frame}
      onFrameChange={setFrame}
      visible={visible}
      onVisibleChange={setVisible}
    />
  )
}

const slider = () => screen.getByRole('slider', { name: 'Forecast hour after departure' })

describe('HeatmapControls', () => {
  const fetchSpy = vi.fn()
  const xhrSpy = vi.fn()

  beforeEach(() => {
    vi.stubGlobal('fetch', fetchSpy)
    vi.spyOn(XMLHttpRequest.prototype, 'open').mockImplementation(xhrSpy)
  })

  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
    fetchSpy.mockClear()
    xhrSpy.mockClear()
  })

  it('starts at the departure hour', () => {
    render(<Controls />)
    expect(slider()).toHaveValue('0')
    expect(screen.getByText('Sat, 6:00 am MST')).toBeInTheDocument()
    expect(screen.getByText('(+0 h)')).toBeInTheDocument()
  })

  it('moving the slider changes the hour and time label without any network request', () => {
    render(<Controls />)

    fireEvent.change(slider(), { target: { value: '5' } })
    expect(slider()).toHaveValue('5')
    expect(screen.getByText('Sat, 11:00 am MST')).toBeInTheDocument()
    expect(screen.getByText('(+5 h)')).toBeInTheDocument()

    fireEvent.change(slider(), { target: { value: '48' } })
    expect(screen.getByText('Mon, 6:00 am MST')).toBeInTheDocument()
    expect(screen.getByText('(+48 h)')).toBeInTheDocument()

    expect(fetchSpy).not.toHaveBeenCalled()
    expect(xhrSpy).not.toHaveBeenCalled()
  })

  it('play steps through the hours, also without any network request', () => {
    vi.useFakeTimers()
    render(<Controls />)

    fireEvent.click(screen.getByRole('button', { name: 'Play forecast animation' }))
    for (let step = 0; step < 3; step++) act(() => vi.advanceTimersByTime(400)) // one hour per 400 ms
    expect(screen.getByText('(+3 h)')).toBeInTheDocument()
    expect(screen.getByText('Sat, 9:00 am MST')).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Pause forecast animation' }))
    act(() => vi.advanceTimersByTime(2000))
    expect(screen.getByText('(+3 h)')).toBeInTheDocument()

    expect(fetchSpy).not.toHaveBeenCalled()
    expect(xhrSpy).not.toHaveBeenCalled()
  })

  it('turning the heatmap off disables the slider and play button', () => {
    render(<Controls />)
    fireEvent.click(screen.getByRole('switch', { name: 'Show heatmap' }))
    expect(slider()).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Play forecast animation' })).toBeDisabled()
  })
})
