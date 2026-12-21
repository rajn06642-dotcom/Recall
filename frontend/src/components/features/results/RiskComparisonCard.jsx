import { ArrowRight, BrainCircuit } from 'lucide-react'
import { motion, useReducedMotion } from 'framer-motion'
import { Badge, RiskBadge } from '../../ui/Badge'
import { Card } from '../../ui/Card'
import { SourceBadge } from '../../ui/SourceBadge'
import { easeOutCalm } from '../../../motion/variants'

export function RiskComparisonCard({ previousPrediction, prediction }) {
  const prefersReduced = useReducedMotion()
  const beforePct = Math.round((previousPrediction?.probability ?? prediction?.probability ?? 0) * 100)
  const afterPct = Math.round((prediction?.probability ?? 0) * 100)
  const delta = afterPct - beforePct

  return (
    <Card tone="analytic" className="p-6 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <BrainCircuit className="h-5 w-5 text-[var(--accent-cyan)]" aria-hidden="true" />
          <h2 className="text-base font-semibold text-[var(--text)]">Updated ML prediction</h2>
        </div>
        <Badge tone="cyan">Analytic model</Badge>
        {prediction?.risk_source ? <SourceBadge source={prediction.risk_source} /> : null}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-[1fr_auto_1fr] items-center gap-4">
        <div className="rounded-2xl border border-[var(--border)] bg-[var(--surface-2)]/60 p-4">
          <p className="text-xs font-medium text-[var(--text-muted)]">Before quiz</p>
          <div className="mt-2 flex items-center justify-between gap-2">
            <span className="text-2xl font-bold tabular-nums text-[var(--text)]">{beforePct}%</span>
            <RiskBadge risk={previousPrediction?.risk || 'medium'} compact />
          </div>
          <div className="mt-3 h-2 w-full rounded-full bg-[var(--surface-solid)] overflow-hidden">
            <div
              className="h-full rounded-full bg-[var(--text-muted)]/60"
              style={{ width: `${beforePct}%` }}
            />
          </div>
        </div>

        <ArrowRight className="h-5 w-5 text-[var(--accent-cyan)] mx-auto rotate-90 sm:rotate-0" aria-hidden="true" />

        <div className="rounded-2xl border border-[var(--accent-cyan)]/30 bg-[var(--accent-cyan-soft)] p-4">
          <p className="text-xs font-medium text-[var(--accent-cyan)]">After quiz</p>
          <div className="mt-2 flex items-center justify-between gap-2">
            <span className="text-2xl font-bold tabular-nums text-[var(--text)]">{afterPct}%</span>
            <RiskBadge risk={prediction?.risk || 'medium'} compact />
          </div>
          <div className="mt-3 h-2 w-full rounded-full bg-[var(--surface-solid)] overflow-hidden">
            <motion.div
              className="h-full rounded-full bg-[var(--accent-cyan)]"
              style={{ width: `${afterPct}%`, transformOrigin: '0% 50%' }}
              initial={prefersReduced ? { scaleX: 1 } : { scaleX: 0 }}
              animate={{ scaleX: 1 }}
              transition={{ duration: prefersReduced ? 0 : 0.7, ease: easeOutCalm }}
            />
          </div>
        </div>
      </div>

      <p className="text-xs text-[var(--text-muted)]">
        Estimated forgetting probability changed by{' '}
        <span className="font-semibold tabular-nums text-[var(--text)]">
          {delta > 0 ? `+${delta}` : delta}%
        </span>
        . Updated retention estimate:{' '}
        <span className="font-semibold tabular-nums text-[var(--accent-cyan)]">
          {prediction?.retention_estimate ?? '—'}%
        </span>
        {prediction?.stability_days ? ` · Stability: ${prediction.stability_days}d` : ''}
        {prediction?.next_review_at ? ` · Next review: ${prediction.next_review_at}` : ''}
        .
      </p>
    </Card>
  )
}
