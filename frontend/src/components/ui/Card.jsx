import { useCallback } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { springSoft } from '../../motion/variants'

export function Card({
  children,
  className = '',
  tone = 'default', // 'default' | 'analytic' | 'ai'
  spotlight = true,
  hoverable = false,
  onClick,
  as = 'div',
  ...props
}) {
  const prefersReduced = useReducedMotion()
  const Component = hoverable || onClick ? motion[as] || motion.div : as

  const handleMouseMove = useCallback(
    (e) => {
      if (!spotlight || prefersReduced) return
      const rect = e.currentTarget.getBoundingClientRect()
      const x = e.clientX - rect.left
      const y = e.clientY - rect.top
      e.currentTarget.style.setProperty('--mx', `${x}px`)
      e.currentTarget.style.setProperty('--my', `${y}px`)
    },
    [spotlight, prefersReduced]
  )

  const toneStyle =
    tone === 'ai'
      ? { '--spotlight-color': 'var(--glow-violet)' }
      : { '--spotlight-color': 'var(--glow-cyan)' }

  const toneBorder =
    tone === 'ai'
      ? 'border-[var(--accent-violet)]/25'
      : tone === 'analytic'
        ? 'border-[var(--accent-cyan)]/20'
        : ''

  const motionProps =
    hoverable || onClick
      ? {
          whileHover: prefersReduced ? undefined : { y: -2 },
          transition: springSoft,
        }
      : {}

  return (
    <Component
      onMouseMove={handleMouseMove}
      onClick={onClick}
      style={toneStyle}
      className={`glass-card ${spotlight ? 'glass-card-spotlight' : ''} rounded-2xl ${toneBorder} ${
        onClick ? 'cursor-pointer' : ''
      } ${className}`}
      {...motionProps}
      {...props}
    >
      {children}
    </Component>
  )
}
