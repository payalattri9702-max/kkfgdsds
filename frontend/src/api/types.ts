export type Mode = 'gate' | 'horizon'

export type MetaResponse = {
  available: { start_date: string; end_date: string }
  gate_presets: { label: string; time: string }[]
  defaults: { mode: Mode; gate: string; horizon_h: number }
  horizon_limits: { min: number; max: number }
  data: {
    fetched_at: string
    actual_rows: number
    forecast_rows: number
    source_urls: Record<string, string>
  }
}

export type ResolvedParams = {
  start: string
  end: string
  mode: Mode
  gate: string
  horizon_h: number
}

export type ForecastPoint = {
  time: string
  forecast_mw: number
  published_at: string
  horizon_h: number
  actual_mw: number
  error_mw: number
}

export type ActualPoint = {
  time: string
  actual_mw: number
}

export type PublishUse = {
  published_at: string
  hours: number
}

export type SeriesResponse = {
  params: ResolvedParams
  coverage: number
  forecasts: ForecastPoint[]
  actuals: ActualPoint[]
  publishes_used: PublishUse[]
}

export type SummaryMetrics = {
  count: number
  mae: number | null
  rmse: number | null
  bias: number | null
  p50_abs: number | null
  p90_abs: number | null
  p95_abs: number | null
  max_abs: number | null
  p10_err: number | null
  p90_err: number | null
  mean_actual: number | null
  nmae_pct: number | null
}

export type CoverMetrics = {
  shortfall_risk_mw: number | null
  surplus_risk_mw: number | null
  bias_mw: number | null
  p90_abs_mw: number | null
  quantile: number
}

export type HourMetric = {
  hour: number
  count: number
  mae: number | null
  bias: number | null
}

export type DailyMetric = {
  date: string
  mae: number | null
  bias: number | null
  max_abs: number | null
}

export type HistogramBin = {
  bin_start: number
  bin_end: number
  count: number
}

export type MetricsResponse = {
  params: ResolvedParams
  coverage: number
  summary: SummaryMetrics
  cover: CoverMetrics
  by_hour: HourMetric[]
  daily: DailyMetric[]
  histogram: HistogramBin[]
}

export type HorizonBucket = {
  horizon: string
  count: number
  mae: number | null
  bias: number | null
  p90_abs: number | null
}

export type DashboardParams = {
  start: string
  end: string
  mode: Mode
  gate: string
  horizonH: number
}
