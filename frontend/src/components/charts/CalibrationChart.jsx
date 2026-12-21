import { useMemo } from 'react'
import { useReducedMotion } from 'framer-motion'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'

function CalTooltip({ active, payload, label }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-xl border border-[var(--border-strong)] bg-[var(--surface-solid)] px-3 py-2 text-xs shadow-lg space-y-1">
      <p className="font-semibold text-[var(--text)]">Bin {label}</p>
      {payload.map((entry) => (
        <p key={entry.dataKey} className="tabular-nums" style={{ color: entry.color }}>
          {entry.name}: {(entry.value * 100).toFixed(1)}%
        </p>
      ))}
    </div>
  )
}

export function CalibrationChart({ bins = [] }) {
  const prefersReduced = useReducedMotion()
  const chartData = useMemo(() => bins, [bins])
  if (!chartData.length) return null

  return (
    <div className="h-56 w-full" role="img" aria-label="Model probability calibration chart">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={chartData} margin={{ top: 10, right: 12, left: -16, bottom: 0 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" vertical={false} />
          <XAxis dataKey="range" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} axisLine={false} tickLine={false} />
          <YAxis
            domain={[0, 1]}
            tick={{ fill: 'var(--text-muted)', fontSize: 11 }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v) => `${Math.round(v * 100)}%`}
          />
          <Tooltip content={<CalTooltip />} />
          <Legend wrapperStyle={{ fontSize: 11 }} />
          <Bar dataKey="mean_pred" name="Mean predicted" fill="var(--accent-cyan)" radius={[6, 6, 0, 0]} isAnimationActive={!prefersReduced} />
          <Bar dataKey="observed_rate" name="Observed forgot rate" fill="var(--accent-violet)" radius={[6, 6, 0, 0]} isAnimationActive={!prefersReduced} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
