import { motion, useReducedMotion } from 'framer-motion'
import { Briefcase } from 'lucide-react'
import { easeOutCalm } from '../../../motion/variants'
import { Badge } from '../../ui/Badge'

export function ScenarioBanner({ industry, text, label = 'Real-world scenario' }) {
  const prefersReduced = useReducedMotion()

  return (
    <motion.div
      initial={prefersReduced ? { opacity: 1 } : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: prefersReduced ? 0 : 0.25, ease: easeOutCalm }}
      className="rounded-2xl border border-[var(--accent-cyan)]/25 bg-[var(--accent-cyan-soft)] p-4 space-y-2"
    >
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="cyan" icon={Briefcase}>
          {industry || 'Applied'}
        </Badge>
        <span className="text-[11px] font-semibold uppercase tracking-wider text-[var(--accent-cyan)]">
          {label}
        </span>
      </div>
      <p className="text-xs sm:text-sm text-[var(--text)] leading-relaxed">{text}</p>
    </motion.div>
  )
}
