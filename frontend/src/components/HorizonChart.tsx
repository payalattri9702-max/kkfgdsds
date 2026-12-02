import { Bar, CartesianGrid, Cell, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { HorizonBucket } from '../api/types'
import { COLOUR, SMALL_CHART_HEIGHT } from '../lib/constants'
import { formatGwTick, formatMw } from '../lib/format'
import { ChartCard } from './ChartCard'

const RANGES: Record<string, [number, number]> = {
  '0-6': [0, 6],
  '6-12': [6, 12],
  '12-24': [12, 24],
  '24-36': [24, 36],
  '36-48': [36, 48],
  '48+': [48, Number.POSITIVE_INFINITY],
}

export function HorizonChart({
  buckets,
  minHorizon,
  maxHorizon,
}: {
  buckets: HorizonBucket[]
  minHorizon: number | null
  maxHorizon: number | null
}) {
  const rows = buckets.map((bucket) => ({
    ...bucket,
    active: overlaps(bucket.horizon, minHorizon, maxHorizon),
  }))
  return (
    <ChartCard title="Error by horizon" subtitle="Highlighted: lead times used by your current selection">
      <div style={{ height: SMALL_CHART_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ top: 20, right: 12, left: 8, bottom: 0 }}>
            <CartesianGrid stroke={COLOUR.grid} />
            <XAxis dataKey="horizon" tick={{ fill: '#334155', fontSize: 12 }} />
            <YAxis tickFormatter={(value: number) => formatGwTick(value)} width={72} tick={{ fill: '#334155', fontSize: 12 }} />
            <Tooltip formatter={(value) => formatMw(typeof value === 'number' ? value : null)} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="mae" name="MAE" isAnimationActive={false}>
              {rows.map((row) => (
                <Cell key={row.horizon} fill={row.active ? COLOUR.forecast : COLOUR.mae} />
              ))}
            </Bar>
            <Line
              dataKey="p90_abs"
              name="P90 absolute"
              stroke={COLOUR.p90}
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  )
}

function overlaps(label: string, minHorizon: number | null, maxHorizon: number | null): boolean {
  if (minHorizon === null || maxHorizon === null) return false
  const range = RANGES[label]
  if (!range) return false
  const [start, end] = range
  return minHorizon < end && maxHorizon >= start
}
