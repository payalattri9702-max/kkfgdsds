import { Bar, CartesianGrid, Cell, ComposedChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { HistogramBin } from '../api/types'
import { COLOUR, SMALL_CHART_HEIGHT } from '../lib/constants'
import { formatGwTick, formatMw, formatSignedMw } from '../lib/format'
import { ChartCard } from './ChartCard'

export function ErrorHistogram({ bins, bias }: { bins: HistogramBin[]; bias: number | null }) {
  const rows = bins.map((bin) => ({
    ...bin,
    mid: (bin.bin_start + bin.bin_end) / 2,
    label: `${formatMw(bin.bin_start)} to ${formatMw(bin.bin_end)}`,
  }))
  return (
    <ChartCard title="Error distribution">
      <div style={{ height: SMALL_CHART_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 28, right: 16, left: 8, bottom: 0 }}>
            <CartesianGrid stroke={COLOUR.grid} />
            <XAxis
              dataKey="mid"
              type="number"
              tickFormatter={(value: number) => formatGwTick(value)}
              tick={{ fill: '#334155', fontSize: 11 }}
              height={32}
            />
            <YAxis tick={{ fill: '#334155', fontSize: 12 }} allowDecimals={false} />
            <Tooltip
              formatter={(value) => [typeof value === 'number' ? value : '—', 'Hours']}
              labelFormatter={(_label, payload) => {
                const row = payload?.[0]?.payload as { label?: string } | undefined
                return row?.label ?? ''
              }}
            />
            <Bar dataKey="count" name="Hours" isAnimationActive={false}>
              {rows.map((row) => (
                <Cell
                  key={`${row.bin_start}-${row.bin_end}`}
                  fill={row.bin_start >= 0 ? COLOUR.positiveBar : COLOUR.mae}
                />
              ))}
            </Bar>
            <ReferenceLine
              x={0}
              stroke={COLOUR.actual}
              label={{ value: '0', position: 'top', content: ReferenceTag }}
            />
            {bias !== null ? (
              <ReferenceLine
                x={bias}
                stroke={COLOUR.bias}
                label={{
                  value: `bias ${formatSignedMw(bias)}`,
                  position: 'top',
                  content: ReferenceTag,
                }}
              />
            ) : null}
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  )
}

function ReferenceTag({ viewBox, value }: { viewBox?: unknown; value?: unknown }) {
  const box =
    viewBox && typeof viewBox === 'object' && 'x' in viewBox
      ? (viewBox as { x?: number; y?: number })
      : undefined
  if (!box || (typeof value !== 'string' && typeof value !== 'number')) return <g />
  const text = String(value)
  const x = box.x ?? 0
  const y = (box.y ?? 0) + 14
  const width = text.length * 6.2 + 12
  return (
    <g>
      <rect x={x - width / 2} y={y - 12} width={width} height={16} rx={2} fill="#ffffff" stroke="#cbd5e1" />
      <text x={x} y={y} textAnchor="middle" fill={COLOUR.actual} fontSize={11}>
        {text}
      </text>
    </g>
  )
}
