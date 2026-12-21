import { motion, useReducedMotion } from 'framer-motion'
import { springSnappy } from '../../../motion/variants'

export function QuizOptionButton({
  index,
  label,
  selected = false,
  state = 'default', // 'default' | 'correct' | 'incorrect'
  disabled = false,
  onClick,
}) {
  const prefersReduced = useReducedMotion()

  const stateClasses =
    state === 'correct'
      ? 'border-[var(--success)] bg-[var(--success-soft)] text-[var(--text)]'
      : state === 'incorrect'
        ? 'border-[var(--danger)] bg-[var(--danger-soft)] text-[var(--text)]'
        : selected
          ? 'border-[var(--accent-cyan)] bg-[var(--accent-cyan-soft)] text-[var(--text)]'
          : 'border-[var(--border)] bg-[var(--surface-2)]/70 text-[var(--text)] hover:border-[var(--border-strong)]'

  const badgeColor =
    state === 'correct'
      ? 'bg-[var(--success)] text-slate-950 border-transparent'
      : state === 'incorrect'
        ? 'bg-[var(--danger)] text-white border-transparent'
        : selected
          ? 'bg-[var(--accent-cyan)] text-slate-950 border-transparent'
          : 'bg-[var(--surface-solid)] text-[var(--text-muted)] border-[var(--border)]'

  return (
    <motion.button
      type="button"
      disabled={disabled}
      onClick={onClick}
      aria-pressed={selected}
      whileHover={prefersReduced || disabled ? undefined : { y: -1, scale: 1.008 }}
      whileTap={prefersReduced || disabled ? undefined : { scale: 0.985 }}
      transition={springSnappy}
      className={`w-full text-left rounded-2xl border p-4 flex items-center gap-3.5 cursor-pointer transition-colors disabled:cursor-default ${stateClasses}`}
    >
      <span
        className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border text-xs font-semibold tabular-nums ${badgeColor}`}
      >
        {selected || state !== 'default' ? (
          <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
            {state === 'incorrect' ? (
              <motion.path
                d="M6 6L14 14M14 6L6 14"
                stroke="currentColor"
                strokeWidth="2.4"
                strokeLinecap="round"
                initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: prefersReduced ? 0 : 0.24 }}
              />
            ) : (
              <motion.path
                d="M4.5 10.5L8.5 14.5L15.5 6.5"
                stroke="currentColor"
                strokeWidth="2.4"
                strokeLinecap="round"
                strokeLinejoin="round"
                initial={prefersReduced ? { pathLength: 1 } : { pathLength: 0 }}
                animate={{ pathLength: 1 }}
                transition={{ duration: prefersReduced ? 0 : 0.26 }}
              />
            )}
          </svg>
        ) : (
          index + 1
        )}
      </span>
      <span className="text-sm sm:text-[15px] leading-snug flex-1">{label}</span>
    </motion.button>
  )
}
