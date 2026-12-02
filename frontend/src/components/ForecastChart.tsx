import {
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import type { SeriesResponse } from '../api/types'
import { COLOUR, CHART_HEIGHT } from '../lib/constants'
import { formatGwTick, formatHours, formatMw, formatSignedMw, formatUkDate, formatUkDateTime, formatUkTime } from '../lib/format'
import { ChartCard } from './ChartCard'

type Row = {
  time: string
  actualMw: number | null
  forecastMw: number | null
  errorMw: number | null
  publishedAt: string | null
  horizonH: number | null
}

export function ForecastChart({ series }: { series: SeriesResponse }) {
  const rows = mergeSeries(series)
  const spanDays = daySpan(series.params.start, series.params.end)
  return (
    <ChartCard title="What you knew when you bought" caption={caption(series)}>
      {rows.length === 0 ? (
        <p className="py-16 text-center text-sm text-slate-700">No hours in this window.</p>
      ) : (
        <div style={{ height: CHART_HEIGHT }}>
          <ResponsiveContainer width="100%" height="100%">
            <ComposedChart data={rows} margin={{ top: 20, right: 12, left: 8, bottom: 0 }}>
              <CartesianGrid stroke={COLOUR.grid} />
              <XAxis
                dataKey="time"
                tickFormatter={(value: string) => (spanDays <= 2 ? formatUkTime(value) : formatUkDate(value))}
                minTickGap={28}
                tick={{ fill: '#334155', fontSize: 12 }}
              />
              <YAxis
                tickFormatter={(value: number) => formatGwTick(value)}
                width={72}
                tick={{ fill: '#334155', fontSize: 12 }}
              />
              <Tooltip content={<ForecastTooltip />} />
              <Legend wrapperStyle={{ fontSize: 12 }} />
              <Line
                type="monotone"
                dataKey="actualMw"
                name="Actual"
                stroke={COLOUR.actual}
                strokeWidth={2}
                dot={false}
                connectNulls
                isAnimationActive={false}
              />
              <Line
                type="monotone"
                dataKey="forecastMw"
                name="Forecast"
                stroke={COLOUR.forecast}
                strokeWidth={2}
                strokeDasharray="6 4"
                dot={false}
                connectNulls
                isAnimationActive={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}
    </ChartCard>
  )
}

function ForecastTooltip({
  active,
  payload,
}: {
  active?: boolean
  payload?: ReadonlyArray<{ payload?: Row }>
}) {
  const row = payload?.[0]?.payload
  if (!active || !row) return null
  return (
    <div className="rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 shadow">
      <p>{formatUkDateTime(row.time)}</p>
      <p>Actual {formatMw(row.actualMw)}</p>
      <p>Forecast {formatMw(row.forecastMw)}</p>
      <p>Error {formatSignedMw(row.errorMw)}</p>
      {row.publishedAt && row.horizonH !== null ? (
        <p>
          published {formatUkDateTime(row.publishedAt)}, {formatHours(row.horizonH)} h ahead
        </p>
      ) : null}
    </div>
  )
}

function mergeSeries(series: SeriesResponse): Row[] {
  const byTime = new Map<string, Row>()
  for (const actual of series.actuals) {
    byTime.set(actual.time, {
      time: actual.time,
      actualMw: actual.actual_mw,
      forecastMw: null,
      errorMw: null,
      publishedAt: null,
      horizonH: null,
    })
  }
  for (const forecast of series.forecasts) {
    const existing = byTime.get(forecast.time)
    const next: Row = {
      time: forecast.time,
      actualMw: existing?.actualMw ?? forecast.actual_mw,
      forecastMw: forecast.forecast_mw,
      errorMw: forecast.error_mw,
      publishedAt: forecast.published_at,
      horizonH: forecast.horizon_h,
    }
    byTime.set(forecast.time, next)
  }
  return [...byTime.values()].sort((a, b) => a.time.localeCompare(b.time))
}

function caption(series: SeriesResponse): string | undefined {
  if (series.forecasts.length === 0) return undefined
  const horizons = series.forecasts.map((row) => row.horizon_h)
  const min = Math.min(...horizons)
  const max = Math.max(...horizons)
  const range = `${formatHours(min)}–${formatHours(max)} h ahead`
  const clocks = new Set(series.publishes_used.map((row) => row.published_at.slice(11, 16)))
  if (clocks.size === 1) {
    const clock = [...clocks][0]
    return `Forecast used: the ${clock} publish from the day before (${range})`
  }
  return `${clocks.size} different forecast runs used (${range})`
}

function daySpan(start: string, end: string): number {
  const from = Date.parse(`${start}T00:00:00Z`)
  const to = Date.parse(`${end}T00:00:00Z`)
  return Math.round((to - from) / 86_400_000) + 1
}
