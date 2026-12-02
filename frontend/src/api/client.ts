import type {
  DashboardParams,
  HorizonBucket,
  MetaResponse,
  MetricsResponse,
  SeriesResponse,
} from './types'

const baseUrl = import.meta.env.VITE_API_BASE_URL ?? ''

type DetailItem = { msg?: string; loc?: unknown[] }

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export async function apiGet<T>(path: string): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${baseUrl}${path}`)
  } catch (error) {
    const message = error instanceof Error ? error.message : 'Network error'
    throw new ApiError(message, 0)
  }
  if (!response.ok) {
    throw new ApiError(await errorMessage(response), response.status)
  }
  return (await response.json()) as T
}

export function getMeta(): Promise<MetaResponse> {
  return apiGet('/api/meta')
}

export function getSeries(params: DashboardParams): Promise<SeriesResponse> {
  return apiGet(`/api/series?${queryString(params)}`)
}

export function getMetrics(params: DashboardParams): Promise<MetricsResponse> {
  return apiGet(`/api/metrics?${queryString(params)}`)
}

export function getErrorByHorizon(start: string, end: string): Promise<HorizonBucket[]> {
  const query = new URLSearchParams({ start, end })
  return apiGet(`/api/error-by-horizon?${query.toString()}`)
}

function queryString(params: DashboardParams): string {
  return new URLSearchParams({
    start: params.start,
    end: params.end,
    mode: params.mode,
    gate: params.gate,
    horizon_h: String(params.horizonH),
  }).toString()
}

async function errorMessage(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    const parsed = formatDetail(body.detail)
    if (parsed) return parsed
  } catch {
    // Response body was not JSON.
  }
  return response.statusText || `Request failed (${response.status})`
}

function formatDetail(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (!Array.isArray(detail)) return ''
  return detail
    .map((item) => {
      if (!item || typeof item !== 'object') return String(item)
      const record = item as DetailItem
      const msg = record.msg ?? 'Invalid value'
      const loc = (record.loc ?? []).filter((part) => part !== 'query' && part !== 'body').join('.')
      return loc ? `${loc}: ${msg}` : msg
    })
    .join('; ')
}
