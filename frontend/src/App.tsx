import type { UseQueryResult } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { useErrorByHorizon, useMeta, useMetrics, useSeries } from './api/hooks'
import { ChartCard, ChartMessage } from './components/ChartCard'
import { ControlsBar } from './components/ControlsBar'
import { DailyErrorChart } from './components/DailyErrorChart'
import { ErrorBanner } from './components/ErrorBanner'
import { ErrorHistogram } from './components/ErrorHistogram'
import { FooterNote } from './components/FooterNote'
import { ForecastChart } from './components/ForecastChart'
import { HorizonChart } from './components/HorizonChart'
import { HourOfDayChart } from './components/HourOfDayChart'
import { InsightBox } from './components/InsightBox'
import { MetricCards } from './components/MetricCards'
import { Skeleton } from './components/Skeleton'
import { useDashboardParams } from './state/useDashboardParams'

function App() {
  const metaQuery = useMeta()
  const { params, setParams } = useDashboardParams(metaQuery.data)
  const seriesQuery = useSeries(params)
  const metricsQuery = useMetrics(params)
  const horizonQuery = useErrorByHorizon(params?.start ?? null, params?.end ?? null)
  const error = metaQuery.error ?? seriesQuery.error ?? metricsQuery.error ?? horizonQuery.error
  const horizons = seriesQuery.data?.forecasts.map((row) => row.horizon_h) ?? []
  const minHorizon = horizons.length ? Math.min(...horizons) : null
  const maxHorizon = horizons.length ? Math.max(...horizons) : null

  return (
    <div className="min-h-screen bg-slate-50 text-slate-950">
      <header className="mx-auto max-w-7xl px-4 pt-6 pb-2">
        <h1 className="text-2xl font-semibold text-slate-950">UK Wind Forecast Monitor</h1>
        <p className="mt-1 text-sm text-slate-700">
          GB national wind · day-ahead buying decisions · January 2026
        </p>
      </header>
      {metaQuery.isPending ? (
        <div className="mx-auto max-w-7xl px-4 py-4">
          <Skeleton className="h-28 w-full" />
        </div>
      ) : metaQuery.isError || !metaQuery.data || !params ? (
        <div className="mx-auto max-w-7xl px-4 py-4">
          <ChartMessage title="Controls" message="Couldn't load the dataset — the API did not respond." />
        </div>
      ) : (
        <ControlsBar meta={metaQuery.data} params={params} onChange={setParams} />
      )}
      <main className="mx-auto flex max-w-7xl flex-col gap-4 px-4 py-4">
        {error ? <ErrorBanner message={error instanceof Error ? error.message : 'Request failed'} /> : null}
        <QueryPanel
          blocked={metaQuery.isError}
          query={seriesQuery}
          title="What you knew when you bought"
          height="h-80"
          render={(series) =>
            series.forecasts.length === 0 ? (
              <ChartCard title="What you knew when you bought">
                <p className="py-16 text-center text-sm text-slate-700">No forecast hours in this window.</p>
              </ChartCard>
            ) : (
              <ForecastChart series={series} />
            )
          }
        />
        <QueryPanel
          blocked={metaQuery.isError}
          query={metricsQuery}
          title="What this means for buying"
          height="h-36"
          render={(metrics) => <InsightBox cover={metrics.cover} />}
        />
        <QueryPanel
          blocked={metaQuery.isError}
          query={metricsQuery}
          title="Summary"
          height="h-28"
          render={(metrics) => <MetricCards metrics={metrics} />}
        />
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <QueryPanel
            blocked={metaQuery.isError}
            query={horizonQuery}
            title="Error by horizon"
            height="h-72"
            render={(buckets) => (
              <HorizonChart buckets={buckets} minHorizon={minHorizon} maxHorizon={maxHorizon} />
            )}
          />
          <QueryPanel
            blocked={metaQuery.isError}
            query={metricsQuery}
            title="Error by UK hour"
            height="h-72"
            render={(metrics) => <HourOfDayChart hours={metrics.by_hour} />}
          />
          <QueryPanel
            blocked={metaQuery.isError}
            query={metricsQuery}
            title="Error distribution"
            height="h-72"
            render={(metrics) => (
              <ErrorHistogram bins={metrics.histogram} bias={metrics.summary.bias} />
            )}
          />
          <QueryPanel
            blocked={metaQuery.isError}
            query={metricsQuery}
            title="Daily MAE"
            height="h-72"
            render={(metrics) => (
              <DailyErrorChart
                days={metrics.daily}
                onSelectDay={(day) => setParams({ start: day, end: day })}
              />
            )}
          />
        </div>
        {metaQuery.data ? <FooterNote meta={metaQuery.data} /> : null}
      </main>
    </div>
  )
}

function QueryPanel<T>({
  blocked = false,
  query,
  title,
  height,
  render,
}: {
  blocked?: boolean
  query: UseQueryResult<T>
  title: string
  height: string
  render: (data: T) => ReactNode
}) {
  if (blocked || query.isError) {
    return <ChartMessage title={title} message="Couldn't load this chart — check the controls above" />
  }
  if (query.isPending || query.data === undefined) {
    return <Skeleton className={`${height} w-full`} />
  }
  return render(query.data)
}

export default App
