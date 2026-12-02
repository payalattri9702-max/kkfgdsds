import { useCallback, useEffect, useState } from 'react'
import type { DashboardParams, MetaResponse, Mode } from '../api/types'
import { GATE_TIME } from '../lib/format'

const DATE = /^\d{4}-\d{2}-\d{2}$/

export function useDashboardParams(meta: MetaResponse | undefined) {
  const [override, setOverride] = useState<DashboardParams | null>(null)
  const params = override ?? (meta ? cleanParams(readRaw(), meta) : null)

  useEffect(() => {
    if (params) writeParams(params)
  }, [params])

  useEffect(() => {
    if (!meta) return
    const onPop = () => setOverride(cleanParams(readRaw(), meta))
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [meta])

  const setParams = useCallback(
    (patch: Partial<DashboardParams>) => {
      setOverride((current) => {
        const base = current ?? (meta ? cleanParams(readRaw(), meta) : null)
        if (!base) return current
        const next = { ...base, ...patch }
        writeParams(next)
        return next
      })
    },
    [meta],
  )

  return { params, setParams }
}

function cleanParams(raw: RawParams, meta: MetaResponse): DashboardParams {
  const defaults = paramsFromMeta(meta)
  const { start_date: first, end_date: last } = meta.available
  let start = validDate(raw.start, first, last) ?? defaults.start
  let end = validDate(raw.end, first, last) ?? defaults.end
  if (start > end) {
    if (defaults.end >= start) end = defaults.end
    else if (defaults.start <= end) start = defaults.start
    else {
      start = defaults.start
      end = defaults.end
    }
  }
  const mode: Mode = raw.mode === 'gate' || raw.mode === 'horizon' ? raw.mode : defaults.mode
  const gate = raw.gate && GATE_TIME.test(raw.gate) ? raw.gate : defaults.gate
  const horizonH = validHorizon(raw.horizon, meta) ?? defaults.horizonH
  return { start, end, mode, gate, horizonH }
}

function paramsFromMeta(meta: MetaResponse): DashboardParams {
  return {
    start: meta.available.start_date,
    end: meta.available.end_date,
    mode: meta.defaults.mode,
    gate: meta.defaults.gate,
    horizonH: meta.defaults.horizon_h,
  }
}

type RawParams = {
  start: string | null
  end: string | null
  mode: string | null
  gate: string | null
  horizon: string | null
}

function readRaw(): RawParams {
  const query = new URLSearchParams(window.location.search)
  return {
    start: query.get('start'),
    end: query.get('end'),
    mode: query.get('mode'),
    gate: query.get('gate'),
    horizon: query.get('horizon_h'),
  }
}

function validDate(value: string | null, first: string, last: string): string | null {
  if (!value || !DATE.test(value) || value < first || value > last) return null
  const [year, month, day] = value.split('-').map(Number)
  const parsed = new Date(Date.UTC(year, month - 1, day))
  if (
    parsed.getUTCFullYear() !== year ||
    parsed.getUTCMonth() !== month - 1 ||
    parsed.getUTCDate() !== day
  ) {
    return null
  }
  return value
}

function validHorizon(value: string | null, meta: MetaResponse): number | null {
  if (value === null || value.trim() === '') return null
  const horizon = Number(value)
  if (!Number.isFinite(horizon)) return null
  if (horizon < meta.horizon_limits.min || horizon > meta.horizon_limits.max) return null
  return horizon
}

function writeParams(params: DashboardParams) {
  const query = new URLSearchParams({
    start: params.start,
    end: params.end,
    mode: params.mode,
    gate: params.gate,
    horizon_h: String(params.horizonH),
  })
  const next = `${window.location.pathname}?${query.toString()}`
  if (`${window.location.pathname}${window.location.search}` !== next) {
    window.history.replaceState(null, '', next)
  }
}
