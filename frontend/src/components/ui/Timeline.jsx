import { motion, useReducedMotion } from 'framer-motion'
import { easeOutCalm } from '../../motion/variants'

export function Timeline({ items = [], className = '' }) {
  const prefersReduced = useReducedMotion()

  if (!items.length) return null

  return (
    <ol className={`relative border-l border-[var(--border-strong)] ml-2.5 space-y-4 ${className}`}>
      {items.map((item, idx) => (
        <motion.li
          key={item.id || idx}
          initial={prefersReduced ? { opacity: 1 } : { opacity: 0, x: -8 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: prefersReduced ? 0 : 0.25, delay: prefersReduced ? 0 : idx * 0.05, ease: easeOutCalm }}
          className="pl-5 relative"
        >
          <span
            aria-hidden="true"
            className="absolute -left-[6px] top-1.5 h-2.5 w-2.5 rounded-full border-2 border-[var(--surface-solid)]"
            style={{ backgroundColor: item.dotColor || 'var(--accent-cyan)' }}
          />
          <div className="rounded-xl border border-[var(--border)] bg-[var(--surface-2)]/70 p-3 space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="font-semibold text-[var(--text)]">{item.title}</span>
              {item.meta ? <span className="text-[var(--text-muted)] tabular-nums">{item.meta}</span> : null}
            </div>
            {item.description ? (
              <p className="text-xs text-[var(--text-muted)] leading-relaxed">{item.description}</p>
            ) : null}
            {item.badges ? <div className="flex flex-wrap gap-1.5 pt-1">{item.badges}</div> : null}
          </div>
        </motion.li>
      ))}
    </ol>
  )
}
