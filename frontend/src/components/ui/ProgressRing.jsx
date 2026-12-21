import { useRef } from 'react'
import { motion, useInView, useReducedMotion } from 'framer-motion'
import { easeOutCalm } from '../../motion/variants'
import { getRiskMeta } from '../../utils/risk'

export function ProgressRing({
  value = 0,
  size = 76,
  strokeWidth = 7,
  risk = null,
  color = null,
  showLabel = true,
  label = null,
  className = '',
}) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, amount: 0.2 })
  const prefersReduced = useReducedMotion()

  const clamped = Math.max(0, Math.min(100, Number(value) || 0))
  const radius = (size - strokeWidth) / 2
  const circumference = 2 * Math.PI * radius
  const targetOffset = circumference - (clamped / 100) * circumference
  const strokeColor = color || (risk ? getRiskMeta(risk).color : 'var(--accent-cyan)')

  return (
    <div
      ref={ref}
      className={`relative inline-flex items-center justify-center shrink-0 ${className}`}
      style={{ width: size, height: size }}
      role="img"
      aria-label={`${clamped}%`}
    >
      <svg width={size} height={size} className="-rotate-90" viewBox={`0 0 ${size} ${size}`}>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--border-strong)"
          strokeOpacity="0.45"
          strokeWidth={strokeWidth}
        />
        <motion.circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          initial={prefersReduced ? { strokeDashoffset: targetOffset } : { strokeDashoffset: circumference }}
          animate={inView ? { strokeDashoffset: targetOffset } : undefined}
          transition={{ duration: prefersReduced ? 0 : 0.9, ease: easeOutCalm }}
        />
      </svg>
      {showLabel ? (
        <span className="absolute text-sm font-semibold tabular-nums text-[var(--text)]">
          {label ?? `${Math.round(clamped)}%`}
        </span>
      ) : null}
    </div>
  )
}
