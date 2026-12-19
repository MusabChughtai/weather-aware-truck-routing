import type { PlanInput, PlanResponse, Place } from './types'

const API_URL = (import.meta.env.VITE_API_URL ?? '').replace(/\/$/, '')

export class ApiError extends Error {
  fields?: Record<string, string[]>
  code?: string

  constructor(message: string, fields?: Record<string, string[]>, code?: string) {
    super(message)
    this.fields = fields
    this.code = code
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(API_URL + path, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new ApiError('Could not reach the server. Check your connection and try again.')
  }
  let body: unknown
  try {
    body = await response.json()
  } catch {
    throw new ApiError(`The server sent an unexpected response (HTTP ${response.status}).`)
  }
  if (!response.ok) {
    const { error, fields, code } = body as { error?: string; fields?: Record<string, string[]>; code?: string }
    throw new ApiError(error ?? `Request failed (HTTP ${response.status}).`, fields, code)
  }
  return body as T
}

export async function geocode(query: string, signal?: AbortSignal): Promise<Place[]> {
  const { results } = await request<{ results: Place[] }>(
    `/api/geocode?q=${encodeURIComponent(query)}`,
    { signal },
  )
  return results
}

export async function timeZoneAt(lat: number, lon: number, signal?: AbortSignal): Promise<string> {
  const { timezone } = await request<{ timezone: string }>(`/api/timezone?lat=${lat}&lon=${lon}`, { signal })
  return timezone
}

export function planTrip(input: PlanInput, signal?: AbortSignal): Promise<PlanResponse> {
  return request<PlanResponse>('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
    signal,
  })
}

export async function health(signal?: AbortSignal): Promise<void> {
  await request<{ status: string }>('/api/health', { signal })
}
