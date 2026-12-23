import { useMemo, useState } from 'react'
import { Sliders } from 'lucide-react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { Badge } from '../ui/Badge'
import { Card } from '../ui/Card'

export function ForgettingSimulatorCard({ initialStability = 6 }) {
  return <Simulator key={initialStability} initialStability={initialStability} />
}

function Simulator({ initialStability }) {
  const clampStability = (val) => Math.min(45, Math.max(1.5, Number(val) || 6))
  const [stability, setStability] = useState(() => clampStability(initialStability))
  const [targetPct, setTargetPct] = useState(80)
  const [spacedEnabled, setSpacedEnabled] = useState(true)


  const sim = useMemo(() => {
    const floor = targetPct / 100
    const points = []
    let curS = stability
    let lastRev = 0
    let reviews = 0

    for (let day = 0; day <= 30; day += 1) {
      const noReview = Math.round(Math.exp(-day / stability) * 100)
      let spaced = Math.exp(-(day - lastRev) / curS)
      if (spacedEnabled && day > 0 && spaced <= floor && day < 30) {
        reviews += 1
        lastRev = day
        curS = curS * 1.85
        spaced = 1.0
      }
      points.push({
        day: `D${day}`,
        noReview,
        spaced: Math.round((spacedEnabled ? spaced : Math.exp(-day / stability)) * 100),
      })
    }

    const firstHitDay = -stability * Math.log(floor)
    const last = points[points.length - 1]
    return {
      points,
      reviews,
      firstWindow: firstHitDay >= 30 ? '> Day 30' : `Day ${firstHitDay.toFixed(1)}`,
      noReviewDay30: last.noReview,
      spacedDay30: last.spaced,
    }
  }, [stability, targetPct, spacedEnabled])

  return (
    <Card tone="analytic" spotlight={false} className="p-5 sm:p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <Sliders className="h-4 w-4 text-[var(--accent-cyan)]" aria-hidden="true" />
            <h2 className="text-base font-semibold text-[var(--text)]">
              Interactive forgetting-curve simulator
            </h2>
          </div>
          <p className="text-xs text-[var(--text-muted)] mt-0.5">
            Explore <code>R(t) = exp(-t / S)</code> over 30 days with or without spaced review resets.
          </p>
        </div>
        <Badge tone="cyan">Prototype Simulator</Badge>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-4 text-xs">
        <label className="space-y-1.5 block">
          <div className="flex justify-between">
            <span className="text-[var(--text-muted)]">Initial stability (S)</span>
            <span className="font-semibold tabular-nums text-[var(--text)]">{stability.toFixed(1)} d</span>
          </div>
          <input
            type="range"
            min="1.5"
            max="45"
            step="0.5"
            value={stability}
            onChange={(e) => setStability(Number(e.target.value))}
            className="w-full accent-[var(--accent-cyan)]"
          />
        </label>

        <label className="space-y-1.5 block">
          <div className="flex justify-between">
            <span className="text-[var(--text-muted)]">Target recall floor</span>
            <span className="font-semibold tabular-nums text-[var(--text)]">{targetPct}%</span>
          </div>
          <input
            type="range"
            min="50"
            max="90"
            step="5"
            value={targetPct}
            onChange={(e) => setTargetPct(Number(e.target.value))}
            className="w-full accent-[var(--accent-cyan)]"
          />
        </label>

        <div className="flex items-center justify-between sm:justify-start gap-2.5 pt-1">
          <input
            id="sim-spaced-toggle"
            type="checkbox"
            checked={spacedEnabled}
            onChange={(e) => setSpacedEnabled(e.target.checked)}
            className="h-4 w-4 accent-[var(--accent-cyan)]"
          />
          <label htmlFor="sim-spaced-toggle" className="text-xs font-medium text-[var(--text)] cursor-pointer">
            Simulate spaced reviews at floor
          </label>
        </div>
      </div>

      <div className="h-56 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={sim.points} margin={{ top: 8, right: 12, left: -16, bottom: 0 }}>
            <CartesianGrid stroke="var(--border)" strokeDasharray="3 3" />
            <XAxis dataKey="day" tick={{ fill: 'var(--text-muted)', fontSize: 11 }} interval={4} />
            <YAxis domain={[0, 100]} tick={{ fill: 'var(--text-muted)', fontSize: 11 }} unit="%" />
            <Tooltip
              contentStyle={{
                background: 'var(--surface-solid)',
                border: '1px solid var(--border)',
                borderRadius: 12,
                fontSize: 12,
              }}
            />
            <ReferenceLine y={targetPct} stroke="var(--warning)" strokeDasharray="4 4" />
            <Line
              type="monotone"
              dataKey="noReview"
              name="No review"
              stroke="var(--danger)"
              strokeDasharray="4 3"
              strokeWidth={2}
              dot={false}
              isAnimationActive={false}
            />
            {spacedEnabled ? (
              <Line
                type="monotone"
                dataKey="spaced"
                name="With spaced reviews"
                stroke="var(--success)"
                strokeWidth={2.5}
                dot={false}
                isAnimationActive={false}
              />
            ) : null}
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
          <p className="text-[var(--text-muted)]">No-review (Day 30)</p>
          <p className="text-base font-bold tabular-nums text-[var(--danger)]">{sim.noReviewDay30}%</p>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
          <p className="text-[var(--text-muted)]">Spaced (Day 30)</p>
          <p className="text-base font-bold tabular-nums text-[var(--success)]">{sim.spacedDay30}%</p>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
          <p className="text-[var(--text-muted)]">First forgetting window</p>
          <p className="text-base font-bold tabular-nums text-[var(--warning)]">{sim.firstWindow}</p>
        </div>
        <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-3">
          <p className="text-[var(--text-muted)]">Simulated reviews</p>
          <p className="text-base font-bold tabular-nums text-[var(--accent-cyan)]">{spacedEnabled ? sim.reviews : 0}</p>
        </div>
      </div>
    </Card>
  )
}
