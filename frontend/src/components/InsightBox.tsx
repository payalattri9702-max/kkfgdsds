import type { CoverMetrics } from '../api/types'
import { formatMw, formatSignedMw } from '../lib/format'

export function InsightBox({ cover }: { cover: CoverMetrics }) {
  const shortfall = cover.shortfall_risk_mw
  const surplus = cover.surplus_risk_mw
  const bias = cover.bias_mw
  return (
    <section className="rounded-xl border-2 border-blue-600 bg-blue-50 px-5 py-4">
      <h2 className="text-base font-semibold text-slate-950">What this means for buying</h2>
      <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Stat label="Shortfall risk (P90)" value={formatMw(shortfall)} />
        <Stat label="Surplus risk (P10)" value={formatMw(surplus)} />
        <Stat label="Average bias" value={bias === null ? '—' : formatSignedMw(bias)} />
      </div>
      <p className="mt-3 text-sm leading-6 text-slate-900">{insightText(cover)}</p>
    </section>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <p className="text-xs font-medium tracking-wide text-slate-600 uppercase">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-950">{value}</p>
    </div>
  )
}

function insightText(cover: CoverMetrics): string {
  const { shortfall_risk_mw: shortfall, surplus_risk_mw: surplus, bias_mw: bias, quantile } = cover
  if (shortfall === null || surplus === null || bias === null) {
    return 'Not enough matched hours to describe a buying range.'
  }
  const inTen = Math.round((quantile - (1 - quantile)) * 10)
  const band = `In ${inTen} out of 10 hours, actual wind landed between ${formatMw(surplus)} above and ${formatMw(shortfall)} below the forecast.`
  if (bias > 0) {
    return `${band} On average the forecast was ${formatMw(bias)} too high, so buying against the raw forecast tends to leave you short.`
  }
  if (bias < 0) {
    return `${band} On average the forecast was ${formatMw(Math.abs(bias))} too low, so buying against the raw forecast tends to leave you long.`
  }
  return `${band} On average the forecast matched actual generation.`
}
