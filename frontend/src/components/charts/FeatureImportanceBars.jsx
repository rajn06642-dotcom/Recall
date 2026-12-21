import { motion, useReducedMotion } from 'framer-motion'
import { easeOutCalm } from '../../motion/variants'

export function FeatureImportanceBars({ features = [] }) {
  const prefersReduced = useReducedMotion()
  const maxWeight = Math.max(0.01, ...features.map((f) => Number(f.weight) || 0))

  return (
    <div className="space-y-3.5">
      {features.map((item, idx) => {
        const pct = Math.round((item.weight || 0) * 100)
        const rel = Math.max(4, Math.round(((item.weight || 0) / maxWeight) * 100))
        return (
          <div key={item.feature} className="space-y-1.5">
            <div className="flex items-center justify-between gap-2 text-xs">
              <span className="font-medium text-[var(--text)] truncate">{item.feature}</span>
              <span className="tabular-nums font-semibold text-[var(--accent-cyan)] shrink-0">
                {pct}%
              </span>
            </div>
            <div className="h-2.5 w-full rounded-full bg-[var(--surface-2)] overflow-hidden">
              <motion.div
                className="h-full rounded-full bg-gradient-to-r from-[var(--accent-cyan)] to-[var(--accent-violet)]"
                style={{ width: `${rel}%`, transformOrigin: '0% 50%' }}
                initial={prefersReduced ? { scaleX: 1 } : { scaleX: 0 }}
                animate={{ scaleX: 1 }}
                transition={{
                  duration: prefersReduced ? 0 : 0.55,
                  delay: prefersReduced ? 0 : idx * 0.08,
                  ease: easeOutCalm,
                }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
