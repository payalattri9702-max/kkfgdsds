import { useEffect, useState } from 'react'
import type { DashboardParams, MetaResponse } from '../api/types'
import { addDays, GATE_TIME } from '../lib/format'

export function ControlsBar({
  meta,
  params,
  onChange,
}: {
  meta: MetaResponse
  params: DashboardParams
  onChange: (patch: Partial<DashboardParams>) => void
}) {
  const [horizonDraft, setHorizonDraft] = useState<number | null>(null)
  const [gateDraft, setGateDraft] = useState(params.gate)
  const [gateSource, setGateSource] = useState(params.gate)
  if (params.gate !== gateSource) {
    setGateSource(params.gate)
    setGateDraft(params.gate)
  }
  const horizon = horizonDraft ?? params.horizonH
  const gateInvalid = !GATE_TIME.test(gateDraft)
  const presetActive = meta.gate_presets.some((preset) => preset.time === params.gate)
  const minDate = meta.available.start_date
  const maxDate = meta.available.end_date
  if (horizonDraft !== null && horizonDraft === params.horizonH) setHorizonDraft(null)

  useEffect(() => {
    if (horizonDraft === null || params.mode !== 'horizon' || horizonDraft === params.horizonH) return
    const timer = window.setTimeout(() => onChange({ horizonH: horizonDraft }), 250)
    return () => window.clearTimeout(timer)
  }, [horizonDraft, onChange, params.horizonH, params.mode])

  function commitGate() {
    if (GATE_TIME.test(gateDraft)) onChange({ gate: gateDraft })
  }

  const weekEnd = addDays(minDate, 6)
  const oneWeekEnd = weekEnd > maxDate ? maxDate : weekEnd

  return (
    <section className="sticky top-0 z-20 border-b border-slate-300 bg-white">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center gap-x-4 gap-y-2 px-4 py-2">
        <div className="flex flex-wrap items-center gap-2">
          <label className="flex items-center gap-1 text-sm text-slate-800">
            Start
            <input
              type="date"
              className="rounded-md border border-slate-300 bg-white px-2 py-1"
              min={minDate}
              max={maxDate}
              value={params.start}
              onChange={(event) => onChange({ start: event.target.value })}
            />
          </label>
          <label className="flex items-center gap-1 text-sm text-slate-800">
            End
            <input
              type="date"
              className="rounded-md border border-slate-300 bg-white px-2 py-1"
              min={minDate}
              max={maxDate}
              value={params.end}
              onChange={(event) => onChange({ end: event.target.value })}
            />
          </label>
          <button
            type="button"
            className="rounded-md border border-slate-300 bg-white px-2 py-1 text-sm text-slate-900"
            onClick={() => onChange({ start: minDate, end: maxDate })}
          >
            Full month
          </button>
          <button
            type="button"
            className="rounded-md border border-slate-300 bg-white px-2 py-1 text-sm text-slate-900"
            onClick={() => onChange({ start: minDate, end: oneWeekEnd })}
          >
            One week
          </button>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-pressed={params.mode === 'gate'}
            className={segmentClass(params.mode === 'gate')}
            onClick={() => onChange({ mode: 'gate' })}
          >
            Decision time
          </button>
          <button
            type="button"
            aria-pressed={params.mode === 'horizon'}
            className={segmentClass(params.mode === 'horizon')}
            onClick={() => onChange({ mode: 'horizon' })}
          >
            Fixed horizon
          </button>
        </div>

        {params.mode === 'gate' ? (
          <div className="flex flex-wrap items-center gap-2">
            {meta.gate_presets.map((preset) => {
              const active = params.gate === preset.time
              const short = preset.label.split(' ')[0]
              return (
                <button
                  key={preset.time}
                  type="button"
                  aria-pressed={active}
                  className={segmentClass(active)}
                  onClick={() => {
                    setGateDraft(preset.time)
                    onChange({ gate: preset.time })
                  }}
                >
                  {short} {preset.time}
                </button>
              )
            })}
            <label className="flex items-center gap-1 text-sm text-slate-800">
              Custom
              <input
                className={`w-24 rounded-md border bg-white px-2 py-1 ${
                  gateInvalid
                    ? 'border-red-600'
                    : presetActive
                      ? 'border-slate-300'
                      : 'border-blue-600 ring-1 ring-blue-600'
                }`}
                value={gateDraft}
                aria-label="Custom gate time"
                aria-invalid={gateInvalid}
                onChange={(event) => setGateDraft(event.target.value)}
                onBlur={commitGate}
                onKeyDown={(event) => {
                  if (event.key === 'Enter') {
                    event.preventDefault()
                    commitGate()
                  }
                }}
              />
            </label>
            {gateInvalid ? (
              <span className="text-xs text-red-700">Use HH:MM, e.g. 09:20</span>
            ) : null}
          </div>
        ) : (
          <label className="flex min-w-56 items-center gap-2 text-sm text-slate-800">
            ≥ {horizon} h ahead
            <input
              type="range"
              className="w-40"
              min={meta.horizon_limits.min}
              max={meta.horizon_limits.max}
              step={1}
              value={horizon}
              aria-label="Minimum horizon in hours"
              onChange={(event) => setHorizonDraft(Number(event.target.value))}
            />
          </label>
        )}

        <p className="w-full text-xs text-slate-700">
          {params.mode === 'gate'
            ? `Showing the latest forecast published before ${params.gate} UK time on the day before delivery.`
            : `Showing the latest forecast published at least ${horizon} hours before delivery.`}
        </p>
      </div>
    </section>
  )
}

function segmentClass(active: boolean): string {
  return active
    ? 'rounded-md bg-blue-600 px-2 py-1 text-sm font-medium text-white'
    : 'rounded-md border border-slate-300 bg-white px-2 py-1 text-sm text-slate-900'
}
