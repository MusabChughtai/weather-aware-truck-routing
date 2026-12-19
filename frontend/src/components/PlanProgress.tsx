import LinearProgress from '@mui/material/LinearProgress'
import Paper from '@mui/material/Paper'
import Step from '@mui/material/Step'
import StepLabel from '@mui/material/StepLabel'
import Stepper from '@mui/material/Stepper'
import { useEffect, useState } from 'react'

// The plan is one request, so steps advance on the typical timing of each stage
// (TomTom routing takes most of the time); the last step waits for the response.
const STEPS = [
  { label: 'Finding truck routes', untilMs: 4500 },
  { label: 'Getting weather at each checkpoint', untilMs: 7500 },
  { label: 'Scoring risk and ranking routes', untilMs: Infinity },
]

export default function PlanProgress() {
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    const started = performance.now()
    const timer = window.setInterval(() => setElapsed(performance.now() - started), 250)
    return () => window.clearInterval(timer)
  }, [])

  const active = STEPS.findIndex((step) => elapsed < step.untilMs)
  return (
    <Paper variant="outlined" sx={{ p: 2 }} role="status" aria-live="polite">
      <LinearProgress sx={{ mb: 2 }} />
      <Stepper activeStep={active} orientation="vertical">
        {STEPS.map((step) => (
          <Step key={step.label}>
            <StepLabel>{step.label}</StepLabel>
          </Step>
        ))}
      </Stepper>
    </Paper>
  )
}
