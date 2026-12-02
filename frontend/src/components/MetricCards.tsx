import type { MetricsResponse } from '../api/types'
import { formatMw, formatPercent } from '../lib/format'

export function MetricCards({ metrics }: { metrics: MetricsResponse }) {
  const summary = metrics.summary
  const bias = summary.bias
  const biasNote = bias === null ? '' : bias > 0 ? 'over-forecast' : bias < 0 ? 'under-forecast' : 'unbiased'
  const cards = [
    {
      label: 'MAE',
      value: formatMw(summary.mae),
      note: summary.nmae_pct === null ? '' : `nMAE ${summary.nmae_pct.toFixed(1)}%`,
    },
    { label: 'Bias', value: formatMw(bias), note: biasNote },
    { label: 'RMSE', value: formatMw(summary.rmse), note: '' },
    {
      label: 'Shortfall risk (P90)',
      value: formatMw(metrics.cover.shortfall_risk_mw),
      note: 'wind below forecast in 1 of 10 hours',
    },
    { label: 'Coverage', value: formatPercent(metrics.coverage), note: `${summary.count} hours` },
  ]
  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-5">
      {cards.map((card) => (
        <article key={card.label} className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm">
          <h2 className="text-xs font-medium tracking-wide text-slate-600 uppercase">{card.label}</h2>
          <p className="mt-2 text-xl font-semibold text-slate-950">{card.value}</p>
          <p className="mt-1 min-h-5 text-sm text-slate-700">{card.note}</p>
        </article>
      ))}
    </section>
  )
}
