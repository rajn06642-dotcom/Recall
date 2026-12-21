import { AnimatePresence, motion, useReducedMotion } from 'framer-motion'
import { Lightbulb } from 'lucide-react'
import { easeOutCalm } from '../../../motion/variants'
import { Button } from '../../ui/Button'

export function HintDrawer({
  hint,
  hintsAllowed,
  usedCount,
  isOpenForCurrent,
  onReveal,
}) {
  const prefersReduced = useReducedMotion()

  if (!hint) return null
  if (hintsAllowed === 0) {
    return (
      <p className="text-xs text-[var(--text-muted)] italic">
        Hints are disabled at Hard level.
      </p>
    )
  }

  const exhausted =
    hintsAllowed !== Infinity && usedCount >= hintsAllowed && !isOpenForCurrent

  return (
    <div className="space-y-2">
      {!isOpenForCurrent ? (
        <Button
          variant="ghost"
          size="sm"
          disabled={exhausted}
          onClick={onReveal}
        >
          <Lightbulb className="h-4 w-4 text-[var(--warning)]" aria-hidden="true" />
          {exhausted
            ? 'Hint limit reached for this quiz'
            : 'Show hint (recorded, no penalty)'}
        </Button>
      ) : null}

      <AnimatePresence>
        {isOpenForCurrent ? (
          <motion.div
            initial={prefersReduced ? { opacity: 0 } : { opacity: 0, height: 0 }}
            animate={prefersReduced ? { opacity: 1 } : { opacity: 1, height: 'auto' }}
            exit={prefersReduced ? { opacity: 0 } : { opacity: 0, height: 0 }}
            transition={{ duration: prefersReduced ? 0.1 : 0.2, ease: easeOutCalm }}
            className="overflow-hidden"
          >
            <div className="rounded-xl border border-[var(--warning)]/30 bg-[var(--warning-soft)] p-3 text-xs text-[var(--text)] flex items-start gap-2.5">
              <Lightbulb className="h-4 w-4 text-[var(--warning)] shrink-0 mt-0.5" aria-hidden="true" />
              <p className="leading-relaxed">{hint}</p>
            </div>
          </motion.div>
        ) : null}
      </AnimatePresence>
    </div>
  )
}
