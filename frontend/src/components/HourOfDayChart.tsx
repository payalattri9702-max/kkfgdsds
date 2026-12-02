import { Bar, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { HourMetric } from '../api/types'
import { COLOUR, SMALL_CHART_HEIGHT } from '../lib/constants'
import { formatGwTick, formatMw } from '../lib/format'
import { ChartCard } from './ChartCard'

export function HourOfDayChart({ hours }: { hours: HourMetric[] }) {
  return (
    <ChartCard title="Error by UK hour">
      <div style={{ height: SMALL_CHART_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={hours} margin={{ top: 20, right: 12, left: 8, bottom: 0 }}>
            <CartesianGrid stroke={COLOUR.grid} />
            <XAxis dataKey="hour" tick={{ fill: '#334155', fontSize: 12 }} />
            <YAxis tickFormatter={(value: number) => formatGwTick(value)} width={72} tick={{ fill: '#334155', fontSize: 12 }} />
            <Tooltip formatter={(value) => formatMw(typeof value === 'number' ? value : null)} />
            <Legend wrapperStyle={{ fontSize: 12 }} />
            <Bar dataKey="mae" name="MAE" fill={COLOUR.mae} isAnimationActive={false} />
            <Line
              dataKey="bias"
              name="Bias"
              stroke={COLOUR.bias}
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
