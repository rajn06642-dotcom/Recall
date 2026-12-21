import { motion, useReducedMotion } from 'framer-motion'
import { springSoft } from '../../motion/variants'
import { getRiskMeta } from '../../utils/risk'

export function Gauge({ probability = 0.5, risk = 'medium', label = 'Forgetting risk' }) {
  const prefersReduced = useReducedMotion()
  const clamped = Math.max(0, Math.min(1, Number(probability) || 0))
  const angle = -90 + clamped * 180
  const meta = getRiskMeta(risk)
  const pct = Math.round(clamped * 100)

  return (
    <div className="flex flex-col items-center">
      <div className="relative w-56 max-w-full">
        <svg viewBox="0 0 220 128" className="w-full h-auto overflow-visible" aria-hidden="true">
          <defs>
            <linearGradient id="kp-gauge-grad" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="var(--success)" />
              <stop offset="50%" stopColor="var(--warning)" />
              <stop offset="100%" stopColor="var(--danger)" />
            </linearGradient>
          </defs>
          {/* Background track */}
          <path
            d="M 22 108 A 88 88 0 0 1 198 108"
            fill="none"
            stroke="var(--border-strong)"
            strokeOpacity="0.4"
            strokeWidth="16"
            strokeLinecap="round"
          />
          {/* Colored arc */}
          <path
            d="M 22 108 A 88 88 0 0 1 198 108"
            fill="none"
            stroke="url(#kp-gauge-grad)"
            strokeWidth="12"
            strokeLinecap="round"
          />
          {/* Needle group */}
          <motion.g
            style={{ transformOrigin: '110px 108px' }}
            initial={prefersReduced ? { rotate: angle } : { rotate: -90 }}
            animate={{ rotate: angle }}
            transition={prefersReduced ? { duration: 0 } : springSoft}
          >
            <line
              x1="110"
              y1="108"
              x2="110"
              y2="34"
              stroke="var(--text)"
              strokeWidth="3.2"
              strokeLinecap="round"
            />
            <circle cx="110" cy="108" r="8" fill={meta.color} />
            <circle cx="110" cy="108" r="3.5" fill="var(--surface-solid)" />
          </motion.g>
        </svg>
        <div className="flex justify-between px-3 -mt-1 text-[11px] text-[var(--text-muted)]">
          <span>Low</span>
          <span>Medium</span>
          <span>High</span>
        </div>
      </div>
      <div className="mt-3 text-center">
        <p className="text-3xl font-bold tabular-nums tracking-tight text-[var(--text)]">{pct}%</p>
        <p className="text-xs text-[var(--text-muted)] mt-0.5">{label}</p>
      </div>
    </div>
  )
}
