import { useMemo } from 'react'
import { useReducedMotion } from 'framer-motion'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

function CurveTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-xl border border-[var(--border-strong)] bg-[var(--surface-solid)] px-3 py-2.5 text-xs shadow-lg space-y-1">
      <p className="font-semibold text-[var(--text)]">Day {label}</p>
      {payload.map((entry) => (
        <div key={entry.dataKey} className="flex items-center justify-between gap-4">
          <span className="flex items-center gap-1.5 text-[var(--text-muted)]">
            <span className="h-2 w-2 rounded-full" style={{ backgroundColor: entry.color }} />
            {entry.name}
          </span>
          <span className="font-semibold tabular-nums text-[var(--text)]">{entry.value}%</span>
        </div>
      ))}
    </div>
  )
}

export function ForgettingCurveChart({
  curve = [],
  todayDay = 0,
  targetPct = 70,
  nextReviewDay = null,
}) {
  const prefersReduced = useReducedMotion()
  const chartData = useMemo(() => curve, [curve])

  return (
    <div className="h-72 w-full" role="img" aria-label="Forgetting curve comparison chart">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={chartData} margin={{ top: 14, right: 16, left: -16, bottom: 4 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
          <XAxis
            dataKey="day"
            tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(d) => `D${d}`}
          />
          <YAxis
            domain={[0, 100]}
            tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `${v}%`}
          />
          <Tooltip content={<CurveTooltip />} />
          <Legend
            wrapperStyle={{ fontSize: 12, color: 'var(--text-muted)', paddingTop: 8 }}
            iconType="circle"
          />
          <ReferenceLine
            y={targetPct}
            stroke="var(--success)"
            strokeDasharray="6 4"
            strokeWidth={1.25}
            label={{
              value: `Target ${targetPct}%`,
              position: 'insideTopRight',
              fill: 'var(--success)',
              fontSize: 10,
            }}
          />
          <ReferenceLine
            x={todayDay}
            stroke="var(--warning)"
            strokeDasharray="4 4"
            strokeWidth={1.5}
            label={{
              value: 'Today',
              position: 'top',
              fill: 'var(--warning)',
              fontSize: 11,
              fontWeight: 600,
            }}
          />
          {nextReviewDay != null && nextReviewDay !== todayDay &&  nextReviewDay >= 0 && nextReviewDay <= 30 ? (
            <ReferenceLine
              x={nextReviewDay}
              stroke="var(--accent-cyan)"
              strokeDasharray="3 3"
              strokeWidth={1.25}
              label={{
                value: 'Next review',
                position: 'insideBottomRight',
                fill: 'var(--accent-cyan)',
                fontSize: 10,
              }}
            />
          ) : null}
          <Line
            type="monotone"
            dataKey="heuristic"
            name="Forgetting-curve estimate"
            stroke="var(--text-muted)"
            strokeWidth={2}
            strokeDasharray="5 5"
            dot={false}
            isAnimationActive={!prefersReduced}
            animationDuration={850}
          />
          <Line
            type="monotone"
            dataKey="model"
            name="Predicted recall"
            stroke="var(--accent-cyan)"
            strokeWidth={2.75}
            dot={{ r: 3, fill: 'var(--accent-cyan)' }}
            activeDot={{ r: 5 }}
            isAnimationActive={!prefersReduced}
            animationDuration={1000}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
