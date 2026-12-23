import { forwardRef } from 'react'
import { motion, useReducedMotion } from 'framer-motion'
import { Loader2 } from 'lucide-react'
import { springSnappy } from '../../motion/variants'

const VARIANTS = {
  primary:
    'primary-action bg-[var(--action)] text-white font-semibold shadow-md hover:shadow-lg hover:brightness-110 border border-transparent',
  ai:
    'primary-action bg-[var(--action)] text-white font-semibold shadow-sm hover:brightness-110 border border-transparent',
  secondary:
    'bg-[var(--surface-2)] text-[var(--text)] border border-[var(--border)] hover:border-[var(--border-strong)]',
  ghost:
    'bg-transparent text-[var(--text-muted)] hover:text-[var(--text)] hover:bg-[var(--surface-2)] border border-transparent',
  danger:
    'bg-[var(--danger-soft)] text-[var(--danger)] border border-[var(--danger)]/30 hover:bg-[var(--danger)] hover:text-white',
}

const SIZES = {
  sm: 'h-9 px-4 text-xs rounded-xl gap-1.5',
  md: 'h-11 px-5 text-sm rounded-xl gap-2',
  lg: 'h-12 px-7 text-base rounded-xl gap-2',
  icon: 'h-10 w-10 rounded-full p-0 justify-center',
}

export const Button = forwardRef(function Button(
  {
    variant = 'primary',
    size = 'md',
    loading = false,
    disabled = false,
    className = '',
    children,
    type = 'button',
    ...props
  },
  ref
) {
  const prefersReduced = useReducedMotion()
  const isDisabled = disabled || loading

  return (
    <motion.button
      ref={ref}
      type={type}
      disabled={isDisabled}
      whileHover={prefersReduced || isDisabled ? undefined : { y: -1, scale: 1.02 }}
      whileTap={prefersReduced || isDisabled ? undefined : { scale: 0.97 }}
      transition={springSnappy}
      className={`inline-flex items-center justify-center whitespace-nowrap select-none cursor-pointer transition-colors disabled:opacity-50 disabled:cursor-not-allowed ${
        VARIANTS[variant] || VARIANTS.primary
      } ${SIZES[size] || SIZES.md} ${className}`}
      {...props}
    >
      {loading ? <Loader2 className="h-4 w-4 animate-spin shrink-0" aria-hidden="true" /> : null}
      {children}
    </motion.button>
  )
})
