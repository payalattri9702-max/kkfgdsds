import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getErrorByHorizon, getMeta, getMetrics, getSeries } from './client'
import type { DashboardParams } from './types'

const staticQuery = {
  staleTime: Infinity,
  placeholderData: keepPreviousData,
}

export function useMeta() {
  return useQuery({
    queryKey: ['meta'],
    queryFn: getMeta,
    staleTime: Infinity,
  })
}

export function useSeries(params: DashboardParams | null) {
  return useQuery({
    queryKey: ['series', params],
    queryFn: () => getSeries(params as DashboardParams),
    enabled: params !== null,
    ...staticQuery,
  })
}

export function useMetrics(params: DashboardParams | null) {
  return useQuery({
    queryKey: ['metrics', params],
    queryFn: () => getMetrics(params as DashboardParams),
    enabled: params !== null,
    ...staticQuery,
  })
}

export function useErrorByHorizon(start: string | null, end: string | null) {
  return useQuery({
    queryKey: ['error-by-horizon', start, end],
    queryFn: () => getErrorByHorizon(start as string, end as string),
    enabled: start !== null && end !== null,
    ...staticQuery,
  })
}
