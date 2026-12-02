import { Bar, CartesianGrid, ComposedChart, LabelList, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import type { DailyMetric } from '../api/types'
import { COLOUR, SMALL_CHART_HEIGHT } from '../lib/constants'
import { formatGwTick, formatMw, formatUkDate } from '../lib/format'
import { ChartCard } from './ChartCard'

export function DailyErrorChart({
  days,
  onSelectDay,
}: {
  days: DailyMetric[]
  onSelectDay: (day: string) => void
}) {
  return (
    <ChartCard title="Daily MAE" caption="Click a bar to zoom to that delivery day.">
      <div style={{ height: SMALL_CHART_HEIGHT }}>
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={withLabels(days)} margin={{ top: 28, right: 12, left: 8, bottom: 0 }}>
            <CartesianGrid stroke={COLOUR.grid} />
            <XAxis
              dataKey="date"
              tickFormatter={(value: string) => formatUkDate(`${value}T12:00:00Z`)}
              minTickGap={16}
              tick={{ fill: '#334155', fontSize: 12 }}
            />
            <YAxis tickFormatter={(value: number) => formatGwTick(value)} width={72} tick={{ fill: '#334155', fontSize: 12 }} />
            <Tooltip
              formatter={(value) => formatMw(typeof value === 'number' ? value : null)}
              labelFormatter={(value) => formatUkDate(`${String(value)}T12:00:00Z`)}
            />
            <Bar
              dataKey="mae"
              name="MAE"
              fill={COLOUR.mae}
              isAnimationActive={false}
              cursor="pointer"
              onClick={(row) => {
                const date = (row as { date?: string }).date
                if (date) onSelectDay(date)
              }}
            >
              <LabelList dataKey="topLabel" position="top" fill={COLOUR.actual} fontSize={10} />
            </Bar>
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </ChartCard>
  )
}

function withLabels(days: DailyMetric[]) {
  const top = new Set(
    days
      .filter((day) => day.mae !== null)
      .sort((left, right) => (right.mae ?? 0) - (left.mae ?? 0))
      .slice(0, 3)
      .map((day) => day.date),
  )
  return days.map((day) => ({
    ...day,
    topLabel: day.mae !== null && top.has(day.date) ? formatMw(day.mae).replace(' MW', '') : '',
  }))
}
