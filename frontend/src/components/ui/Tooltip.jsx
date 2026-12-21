import { useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { scaleIn } from '../../motion/variants'

export function Tooltip({ content, children, className = '' }) {
  const [open, setOpen] = useState(false)

  if (!content) return children

  return (
    <span
      className={`relative inline-flex ${className}`}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocus={() => setOpen(true)}
      onBlur={() => setOpen(false)}
    >
      {children}
      <AnimatePresence>
        {open ? (
          <motion.span
            role="tooltip"
            variants={scaleIn}
            initial="hidden"
            animate="visible"
            exit="exit"
            className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-2 z-50 whitespace-nowrap rounded-lg border border-[var(--border-strong)] bg-[var(--surface-solid)] px-2.5 py-1.5 text-xs font-medium text-[var(--text)] shadow-lg"
          >
            {content}
          </motion.span>
        ) : null}
      </AnimatePresence>
    </span>
  )
}
