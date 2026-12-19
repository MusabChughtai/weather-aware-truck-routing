import Alert from '@mui/material/Alert'
import CircularProgress from '@mui/material/CircularProgress'
import { useEffect, useState } from 'react'
import { health } from '../api/client'

const SLOW_AFTER_MS = 2500 // a warm server answers well within this
const RETRY_EVERY_MS = 5000
const GIVE_UP_AFTER_MS = 120_000

type State = 'checking' | 'waking' | 'ready' | 'down'

/**
 * Pings /api/health when the page opens. The API runs on a free host that sleeps when idle and
 * takes up to a minute to start; if the first answer is slow, say so instead of leaving the user guessing.
 */
export default function ServerWakeup() {
  const [state, setState] = useState<State>('checking')

  useEffect(() => {
    const controller = new AbortController()
    const started = Date.now()
    const slow = window.setTimeout(() => setState((s) => (s === 'checking' ? 'waking' : s)), SLOW_AFTER_MS)
    let retry: number | undefined

    const ping = async () => {
      try {
        await health(controller.signal)
        window.clearTimeout(slow)
        setState('ready')
      } catch {
        if (controller.signal.aborted) return
        if (Date.now() - started > GIVE_UP_AFTER_MS) {
          window.clearTimeout(slow)
          setState('down')
        } else {
          retry = window.setTimeout(ping, RETRY_EVERY_MS)
        }
      }
    }
    void ping()

    return () => {
      controller.abort()
      window.clearTimeout(slow)
      window.clearTimeout(retry)
    }
  }, [])

  if (state === 'waking') {
    return (
      <Alert severity="info" icon={<CircularProgress size={18} />}>
        Waking up the server… The free hosting plan sleeps when idle, so this can take up to a minute.
      </Alert>
    )
  }
  if (state === 'down') {
    return <Alert severity="warning">The server is not responding. Please try again in a few minutes.</Alert>
  }
  return null
}
