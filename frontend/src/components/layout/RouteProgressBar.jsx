import { motion, useReducedMotion } from 'framer-motion'
import { easeOutCalm } from '../../motion/variants'

export function RouteProgressBar({ active = true }) {
  const prefersReduced = useReducedMotion()
  if (!active) return null

  return (
    <div className="fixed top-0 left-0 right-0 z-[70] h-0.5 bg-transparent overflow-hidden pointer-events-none">
      <motion.div
        className="h-full bg-gradient-to-r from-[var(--accent-cyan)] via-[var(--accent-violet)] to-[var(--accent-cyan)]"
        style={{ transformOrigin: '0% 50%' }}
        initial={prefersReduced ? { scaleX: 1, opacity: 0.7 } : { scaleX: 0, opacity: 1 }}
        animate={prefersReduced ? { scaleX: 1, opacity: 0.7 } : { scaleX: [0, 0.7, 0.92] }}
        transition={{ duration: prefersReduced ? 0 : 0.9, ease: easeOutCalm }}
      />
    </div>
  )
}
